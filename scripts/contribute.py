#!/usr/bin/env python3
"""Send the maintainer a scrubbed report: what you changed, what confused you, what worked. No personal content.
Builds a report that is a distillation of your own logs (usage totals, build log entries, chat audit counts) plus your notes (you type them) and counts only: kit version, which modules are on, how many
cards / people / privacy blocks (numbers, never text), your OS. Then scrubs it (your name, home folder, emails, phones,
ID numbers, your never-send words, the names of people in your People/ folder) and REFUSES if any health-care record is left.
You read the report before anything leaves the machine.

Two ways to hand it in:
  1. No GitHub:   contribute.py --note "..."       writes the report file; you send that file (email, message).
  2. With GitHub: contribute.py --note "..." --pr  opens a pull request with `gh` (after you type yes).
Use: contribute.py [--note TEXT | --note-file FILE] [--out FILE] [--pr] [--yes] [--dry-run]
"""
import datetime
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import buildlog, cards, cli, config as C, manifest, privacy  # noqa: E402
import chat_audit  # noqa: E402
import usage_report  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROMPTS = ("What did you change or add to your copy of the kit?", "What confused you or did not work?", "What worked well, or what would you add?")


# Secrets that must never leave, matched before anything else. (label, regex, case-insensitive?, replacement)
SECRET_PATTERNS = [
    ("API key (sk-or-...)", r"\bsk-or-[A-Za-z0-9_-]{16,}", False, None),
    ("API key (sk-...)", r"\bsk-[A-Za-z0-9_-]{20,}", False, None),
    ("GitHub token (ghp_...)", r"\bgh[pousr]_[A-Za-z0-9]{30,}", False, None),
    ("GitHub token (github_pat_...)", r"\bgithub_pat_[A-Za-z0-9_]{20,}", False, None),
    ("AWS key (AKIA...)", r"\bAKIA[0-9A-Z]{16}\b", False, None),
    ("long hex secret", r"\b[0-9a-fA-F]{32,}\b", False, None),
    ("long random secret", r"(?<![\w/.+-])(?=[A-Za-z0-9+_-]*\d)(?=[A-Za-z0-9+_-]*[a-z])(?=[A-Za-z0-9+_-]*[A-Z])[A-Za-z0-9+_-]{40,}={0,2}(?![\w/.+-])", False, None),
    ("password or secret typed in", r"\b((?:password|passwd|pwd|passphrase|secret|api[_ -]?key|token)\s*[:=]\s*)\S+", True, r"\1[removed]"),
]


class Refused(Exception):
    pass


def kit_version():
    m = re.search(r"^## (v[\w.]+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "unknown"


def contributor_id(cfg):
    """A random id kept in your private folder, so reports from one person group together without a name."""
    f = C.private_dir(cfg) / "contribute" / "id.txt"
    if cfg.get("_dry") and not f.exists():
        return "dry-run"
    if f.exists():
        return f.read_text().strip()
    cid = hashlib.sha1(uuid.uuid4().bytes).hexdigest()[:8]
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(cid)
    except OSError:
        pass
    return cid


def people_names(cfg):
    d = C.vault(cfg) / cfg["crm"]["dir"]
    return [p.stem for p in d.glob("*.md") if p.name != "README.md"] if d.is_dir() else []


def counts(cfg):
    cs = cards.load_cards(cfg).values()
    blocks = 0
    lp = privacy.log_path(cfg)
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            try:
                blocks += 1 if json.loads(line).get("blocked") else 0
            except ValueError:
                pass
    return {"cards": len(cs), "cards waiting for review": sum(1 for c in cs if c.get("status") == "needs_review"),
            "people notes": len(people_names(cfg)), "privacy blocks": blocks}


def scrub(cfg, text):
    """Remove what must not leave. Returns (clean_text, notes). Raises Refused on health-care record content."""
    notes = []
    if any(f["category"] == "health" for f in privacy.scan(cfg, text)):
        raise Refused("the text mentions health-care records. Remove it and run again; nothing was written.")
    terms = [cfg["user"]["name"], os.path.expanduser("~"), str(C.vault(cfg)), str(C.private_dir(cfg)), os.environ.get("USER", ""), os.environ.get("USERNAME", "")]
    terms += people_names(cfg) + list(cfg["models"].get("never_send_terms", [])) + list(cfg["privacy"].get("extra_terms", []))
    for t in sorted({t for t in terms if t and len(t) > 2 and t.lower() not in ("friend", "user")}, key=len, reverse=True):
        new = re.sub(re.escape(t), "[removed]", text, flags=re.I)
        if new != text:
            notes.append("removed a path" if "/" in t or "\\" in t else "removed a name or word of yours")
            text = new
    for label, rx, ci, repl in SECRET_PATTERNS:
        new = re.sub(rx, repl or "[removed secret]", text, flags=re.I if ci else 0)
        if new != text:
            notes.append("removed " + label)
            text = new
    for label, rx in privacy.CONTACT_PATTERNS + privacy.ID_PATTERNS:
        new = re.sub(rx, "[removed %s]" % label.split(" (")[0], text, flags=re.I)
        if new != text:
            notes.append("removed " + label)
            text = new
    return text, notes


def changed_section(cfg, root=ROOT):
    """Names of files that differ from what the kit shipped. Nothing about what is inside them."""
    kit = manifest.compare(root)
    lines = []
    if kit is None:
        lines.append("- kit files: no shipped list found (kit-manifest.json), so this could not be checked")
    else:
        for label, names in zip(("changed", "added", "removed"), kit):
            lines.append("- kit files %s: %s" % (label, ", ".join(names) or "none"))
    changed, added = manifest.vault_changes(C.vault(cfg), root)
    lines.append("- vault prompts and templates changed: %s" % (", ".join(changed) or "none"))
    lines.append("- vault prompts and templates added: %s" % (", ".join(added) or "none"))
    return "\n".join(lines)


def chat_audit_section(cfg):
    c = chat_audit.latest_counts(cfg)
    if not c:
        return "- not run (python3 scripts/chat_audit.py)"
    keys = ("days with chats", "chats", "turns", "asks spotted", "asks that look routed")
    if not isinstance(c, dict):
        return "- not run (python3 scripts/chat_audit.py)"
    return "\n".join("- %s: %d" % (k, c[k]) for k in keys if isinstance(c.get(k), int))


def build_report(cfg, note):
    if not cfg.get("_dry"):
        buildlog.check(cfg)
    on = sorted(k for k, v in cfg["modules"].items() if v)
    off = sorted(k for k, v in cfg["modules"].items() if not v)
    body = ["# Kit report", "",
            "- id: %s" % contributor_id(cfg), "- date: %s" % datetime.date.today().isoformat(),
            "- kit version: %s" % kit_version(), "- system: %s, Python %s" % (platform.system(), platform.python_version()),
            "- classifier: %s" % cfg["models"]["classifier_provider"], "- privacy gate mode: %s" % cfg["privacy"]["mode"],
            "- modules on: %s" % ", ".join(on), "- modules off: %s" % ", ".join(off), "", "## Numbers (counts only)"]
    body += ["- %s: %d" % kv for kv in counts(cfg).items()]
    body += ["", "## Model usage (counts and totals only)", "", usage_report.render(usage_report.read(cfg)), "",
             "## What I changed (file names only, never contents)", "", changed_section(cfg)]
    body += ["", "## Build log (names, dates and your own why lines; never contents)", "", buildlog.render(buildlog.read(cfg, 60)),
             "", "## Chat audit (counts only, never a chat line)", "", chat_audit_section(cfg)]
    body += ["", "## In my words", "", note.strip() or "(nothing written)", ""]
    return "\n".join(body)


def run(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def uncommitted(runner=run):
    """Names of kit files with changes not yet committed, or None when this is not a git clone. config.toml is ignored by git."""
    try:
        if runner(["git", "rev-parse", "--git-dir"]).returncode != 0:
            return None
        r = runner(["git", "status", "--porcelain"])
    except OSError:
        return None
    if r.returncode != 0:
        return None
    return [l[3:].strip() for l in r.stdout.splitlines() if l.strip() and not l[3:].strip().startswith("contributions/")]


def commit_warning(names):
    if not names:
        return ""
    return ("warning: your kit folder has %d uncommitted change(s): %s. Commit them first (git add -A, then git commit -m \"what I changed\") "
            "so what you improved can come back as a pull request. config.toml (your keys and settings) is never part of it."
            % (len(names), ", ".join(names[:8]) + (" ..." if len(names) > 8 else "")))


def open_pr(report_path, runner=run, root=ROOT):
    """Branch, add contributions/<file>, commit, push (your own fork if needed), open the PR. Returns to your branch."""
    if runner(["git", "rev-parse", "--git-dir"]).returncode != 0:
        raise Refused("this copy of the kit is not a git clone, so there is no pull request to make. Send the file instead.")
    if runner is run and not shutil.which("gh"):
        raise Refused("GitHub CLI (gh) is not installed (see docs/INSTALL.md). Send the report file instead.")
    if runner(["gh", "auth", "status"]).returncode != 0:
        raise Refused("gh is not signed in. Run: gh auth login   (or send the report file instead)")
    start = runner(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip() or "main"
    name = pathlib.Path(report_path).name
    branch = "contrib/" + pathlib.Path(name).stem
    dest = pathlib.Path(root) / "contributions" / name
    dest.parent.mkdir(exist_ok=True)
    shutil.copy2(report_path, dest)
    try:
        for s in (["git", "checkout", "-b", branch], ["git", "add", "--", "contributions/" + name],
                  ["git", "commit", "-m", "Kit report " + name, "--", "contributions/" + name]):
            r = runner(s)
            if r.returncode != 0:
                raise Refused("%s failed: %s" % (" ".join(s[:2]), r.stderr.strip()[:200]))
        r = runner(["git", "push", "-u", "origin", branch])
        if r.returncode != 0:                                   # no write access: use your own fork
            runner(["gh", "repo", "fork", "--remote", "--remote-name", "fork"])
            r = runner(["git", "push", "-u", "fork", branch])
            if r.returncode != 0:
                raise Refused("could not push: %s. Send the report file instead." % r.stderr.strip()[:200])
        r = runner(["gh", "pr", "create", "--title", "Kit report " + name,
                    "--body", "A scrubbed report from a kit user (counts and notes only). Nothing personal."])
        if r.returncode != 0:
            raise Refused("could not open the pull request: %s" % r.stderr.strip()[:200])
        return r.stdout.strip()
    finally:
        runner(["git", "checkout", start])


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("--note", help="your notes, in your words (otherwise you are asked three questions)")
    p.add_argument("--note-file")
    p.add_argument("--out", help="where to write the report (default: private_dir/contribute/)")
    p.add_argument("--pr", action="store_true", help="also open a pull request with gh (asks first)")
    p.add_argument("--yes", action="store_true", help="skip the typed yes for the pull request (you have read the report)")
    args, cfg = cli.start(p, None, argv)
    cfg["_dry"] = args.dry_run
    w = commit_warning(uncommitted())
    if w:
        print(w + "\n")
    if args.note_file:
        note = pathlib.Path(args.note_file).read_text(encoding="utf-8")
    elif args.note is not None:
        note = args.note
    elif sys.stdin.isatty() and not args.dry_run:
        note = "\n\n".join("**%s**\n%s" % (q, input(q + " ")) for q in PROMPTS)
    else:
        note = ""
    try:
        text, notes = scrub(cfg, build_report(cfg, note))
    except Refused as e:
        print("refused:", e)
        return 4
    out = pathlib.Path(args.out) if args.out else C.private_dir(cfg) / "contribute" / ("report-%s-%s.md" % (datetime.date.today().strftime("%Y%m%d"), contributor_id(cfg)))
    print(text)
    print("\n--- scrubbed: %s ---" % ("; ".join(sorted(set(notes))) or "nothing needed removing"))
    if args.dry_run:
        print("[dry-run] would write", out)
        return 0
    out = cli.write_new(out, text)
    print("report written:", out)
    if not args.pr:
        print("Send that file to the person who gave you the kit. Nothing has left your computer.")
        return 0
    if not args.yes and input("Open a pull request with exactly this report? Type yes: ").strip().lower() != "yes":
        print("not sent")
        return 0
    try:
        print("pull request:", open_pr(out))
    except Refused as e:
        print("not sent:", e)
        return 5
    return 0


if __name__ == "__main__":
    sys.exit(main())
