#!/usr/bin/env python3
"""Setup walk-through: asks a few questions, writes config.toml, builds your vault from vault-template/
and fills the blanks in your rulebook (CLAUDE.md), AREAS.md and NOW.md, plus one ledger per life area (Ledgers/).
Works on a new folder or on a vault you already have: it only adds what is missing and never changes, moves
or overwrites a file that exists. If your vault already has a CLAUDE.md, the kit's rules go in CLAUDE.kit.md.

  python3 setup.py                        ask in the terminal
  python3 setup.py --answers file.json    no questions (for tests or a second machine)
  python3 setup.py --dry-run              show what would be written
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
if sys.version_info < (3, 11):    # say it plainly before anything else can fail on an old Python
    sys.exit("UPDATE NEEDED: this is Python %d.%d.%d and the kit needs Python 3.11 or newer. Install it from python.org, "
             "then run this again (Windows: py -3 setup.py)." % sys.version_info[:3])
from kitlib import config as C  # noqa: E402

QUESTIONS = [
    ("name", "What should your assistant call you?", "Friend"),
    ("timezone", "Your timezone (e.g. America/Toronto, Europe/London, UTC)", "UTC"),
    ("vault", "Your vault folder: a new folder is created, or give the vault you already have (nothing in it is changed)", "~/MyVault"),
    ("areas", "Your life areas, comma separated. Each gets its own ledger, so list every area that matters to you, as many as you like (e.g. Health, Work, Family, Money, Learning)", "Health, Work, Relationships, Money, Learning"),
    ("goals", "Your top three goals for the next 90 days, separated by ';'", "Sleep well; Ship one project; Call family weekly"),
    ("optional", "Optional modules to switch on, from: messages, photos, voice, people (comma separated, or none). They are off unless you say so", "none"),
    ("provider", "Classifier for your inbox: offline (free, rules) | openrouter | anthropic", "offline"),
]


OPTIONAL = ("messages", "photos", "voice", "people")   # off by default; v1 ships the switches, not the importers


def check_tools(out=print, version=None, which=shutil.which):
    """Say plainly what to install or update. Returns the list of problems (never stops setup)."""
    v = version or sys.version_info[:3]
    problems = []
    if tuple(v[:2]) < (3, 11):
        problems.append("Python %d.%d.%d is too old: install Python 3.11 or newer from python.org (the kit needs 3.11+)." % tuple(v[:3]))
    if not which("git"):
        problems.append("git is not installed: get it from git-scm.com (needed for updates and snapshots).")
    if not which("gh"):
        out("note: GitHub CLI (gh) is not installed. Optional: only needed to contribute by pull request (github.com/cli/cli/releases).")
    for pr in problems:
        out("UPDATE NEEDED: " + pr)
    if not problems:
        out("tools check: Python %d.%d and git are fine." % tuple(v[:2]))
    return problems


def ask(q, default):
    try:
        a = input("%s [%s]: " % (q, default)).strip()
    except EOFError:
        a = ""
    return a or default


def toml_str(s):
    return '"%s"' % str(s).replace("\\", "\\\\").replace('"', '\\"')


def area_names(a):
    """The areas from the answers, cleaned for file names, no repeats."""
    out, seen = [], set()
    for x in str(a.get("areas", "")).split(","):
        name = re.sub(r"\s*-\s*", "-", re.sub(r'[\\/:*?"<>|#\[\]^]', "-", x)).strip(" -")
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append(name)
    return out


def ledger_pages(a):
    return ["LEDGER.md"] + ["Ledgers/%s.md" % n for n in area_names(a)]


AREA_LEDGER = """---
origin: self
area: {area}
---
# {area} ledger

Everything in {area} you might do someday, one line each. Add `due:YYYY-MM-DD` (a real deadline) and `p1` to `p4` when you know them. New captures land in `LEDGER.md` first; the Sunday reset moves each one to its area. Finished rows go under Done, never deleted.

## Open

## Done
"""


def render_config(a):
    base = (ROOT / "config.example.toml").read_text(encoding="utf-8")
    vault = a["vault"].rstrip("/\\")
    private = vault + "-private"
    subs = {
        'name = "Friend"': "name = %s" % toml_str(a["name"]),
        'timezone = "UTC"                    # e.g. "America/Toronto"': "timezone = %s" % toml_str(a["timezone"]),
        'vault = "~/MyVault" ': "vault = %s " % toml_str(vault),
        'private_dir = "~/MyVault-private"': "private_dir = %s" % toml_str(private),
        'classifier_provider = "offline"': "classifier_provider = %s" % toml_str(a["provider"]),
        '"~/MyVault-private/snapshots"': toml_str(private + "/snapshots"),
        '"~/MyVault-private/delta"': toml_str(private + "/delta"),
        '"~/MyVault-private/ledger/data.json"': toml_str(private + "/ledger/data.json"),
        '"~/MyVault-backups"': toml_str(vault + "-backups"),
        'pages = ["LEDGER.md"]': "pages = [%s]" % ", ".join(toml_str(x) for x in ledger_pages(a)),
    }
    if a.get("provider") == "anthropic":      # the key lives under the provider's own name
        subs['key_name = "openrouter"'] = 'key_name = "anthropic"'
    chosen = {x.strip().lower() for x in str(a.get("optional", "none")).split(",") if x.strip()}
    for mod in OPTIONAL:
        subs["%s = false" % mod] = "%s = %s" % (mod, "true" if mod in chosen else "false")
    for old, new in subs.items():
        if old not in base:
            raise SystemExit("setup.py out of step with config.example.toml: %r" % old)
        base = base.replace(old, new)
    return base


KIT_PATH_FILE = "kit-path.txt"    # in the vault: where the kit was when setup last ran (kit-owned; lets a re-run update the path)
KIT_FILES = ("CLAUDE.md", "CLAUDE.kit.md", "People/README.md", "Prompts/morning.md", "Prompts/night.md",
             "Prompts/sunday.md", "Prompts/intake.md")    # the only vault files that carry the kit path


def kit_path():
    """The kit folder as an absolute path with forward slashes: Python on Windows accepts them, and it avoids backslash escapes."""
    return ROOT.as_posix()


def refresh_kit_path(vault, dry):
    """Re-run on an existing vault: if the kit moved, swap the old path for the new one in the kit's own files only
    (never in the friend's notes). Returns the number of files changed."""
    rec = vault / KIT_PATH_FILE
    new = kit_path()
    old = rec.read_text(encoding="utf-8").strip() if rec.exists() else ""
    changed = 0
    for rel in KIT_FILES:                         # a kit file that still holds the blank gets it filled (only the blank)
        f = vault / rel
        if f.is_file() and "{{KIT}}" in f.read_text(encoding="utf-8"):
            changed += 1
            if not dry:
                f.write_text(f.read_text(encoding="utf-8").replace("{{KIT}}", new), encoding="utf-8")
    if old and old != new:
        # the whole old path only: when the new folder's name starts with the old one (kit -> kit-2),
        # a plain replace would turn the new path into kit-2-2
        whole_old = re.compile(re.escape(old) + r"(?=[/\"'`\s]|$)")
        for rel in KIT_FILES:
            f = vault / rel
            if not f.is_file():
                continue
            t = f.read_text(encoding="utf-8")
            t2 = whole_old.sub(lambda _m: new, t)
            if t2 != t:
                changed += 1
                if not dry:
                    f.write_text(t2, encoding="utf-8")
        print("kit moved: updated its path in %d vault file(s) (%s -> %s)" % (changed, old, new))
    if not dry and old != new:
        rec.write_text(new + "\n", encoding="utf-8")
    return changed


def fill(text, a):
    areas = [x.strip() for x in a["areas"].split(",") if x.strip()]
    goals = [x.strip() for x in a["goals"].split(";") if x.strip()]
    rep = {
        "{{KIT}}": kit_path(), "{{NAME}}": a["name"], "{{TIMEZONE}}": a["timezone"],
        "{{AREAS_LIST}}": "\n".join("- %s" % x for x in areas),
        "{{AREAS_TABLE}}": "\n".join("| %s | WARM | |" % x for x in areas),
        "{{GOALS_LIST}}": "\n".join("%d. %s" % (i, g) for i, g in enumerate(goals, 1)),
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def build_vault(a, dry):
    """Returns True when the kit's rules went to CLAUDE.kit.md because the vault already had its own CLAUDE.md."""
    vault = pathlib.Path(C.expand(a["vault"]))
    existing = vault.is_dir() and next(vault.rglob("*.md"), None) is not None
    if existing:
        print("existing vault found at %s: the kit adds only what is missing. Nothing of yours is changed, moved or overwritten." % vault)
    made, kept, kit_rules = 0, [], False
    for src in sorted((ROOT / "vault-template").rglob("*")):
        rel = src.relative_to(ROOT / "vault-template")
        dst = vault / rel
        if src.is_dir():
            if not dry:
                dst.mkdir(parents=True, exist_ok=True)
            continue
        if rel == pathlib.Path("CLAUDE.md") and dst.exists():
            dst = vault / "CLAUDE.kit.md"     # their own rulebook stays theirs; the kit's sits beside it
            kit_rules = not dst.exists()
        if dst.exists():
            kept.append(str(rel))
            continue
        made += 1
        if dry:
            print("[dry-run] would create", dst)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".md":
            dst.write_text(fill(src.read_text(encoding="utf-8"), a), encoding="utf-8")
        else:
            shutil.copy2(src, dst)
    for name in area_names(a):                # one ledger per life area
        dst = vault / "Ledgers" / ("%s.md" % name)
        if dst.exists():
            kept.append("Ledgers/%s.md" % name)
            continue
        made += 1
        if dry:
            print("[dry-run] would create", dst)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(AREA_LEDGER.format(area=name), encoding="utf-8")
    refresh_kit_path(vault, dry)
    for d in ("Inbox/_processed", "Inbox/_dropped", "Review", "Routed"):
        if not dry:
            (vault / d).mkdir(parents=True, exist_ok=True)
    print("vault %s: %d files created, %d already there (left alone)" % (vault, made, len(kept)))
    if existing and kept:
        print("  left alone: %s%s" % (", ".join(kept[:12]), " and %d more" % (len(kept) - 12) if len(kept) > 12 else ""))
    return kit_rules


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--answers", help="JSON file with the answers (keys: %s)" % ", ".join(q[0] for q in QUESTIONS))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", help="where to write config.toml (default: next to setup.py)")
    p.add_argument("--force", action="store_true", help="replace an existing config.toml (a .bak copy is kept)")
    args = p.parse_args(argv)
    check_tools()
    a = {k: d for k, _, d in QUESTIONS}
    if args.answers:
        a.update(json.loads(pathlib.Path(args.answers).read_text(encoding="utf-8")))
    else:
        print("Welcome. Five minutes, %d questions. Here they all are, so you can think about them first:" % len(QUESTIONS))
        for i, (_, q, d) in enumerate(QUESTIONS, 1):
            print("  %d. %s [%s]" % (i, q, d))
        print("\nNow one at a time. Press Enter to accept the [default]. (To answer them all in one go, type `start kit` in the Claude app.)\n")
        for k, q, d in QUESTIONS:
            a[k] = ask(q, d)
    bad = [x.strip() for x in str(a["optional"]).split(",") if x.strip().lower() not in OPTIONAL + ("none",)]
    if bad:
        raise SystemExit("optional modules can only be: %s (you wrote %s)" % (", ".join(OPTIONAL), ", ".join(bad)))
    if a["provider"] not in ("offline", "openrouter", "anthropic"):
        raise SystemExit("provider must be offline, openrouter or anthropic")
    cfg_path = pathlib.Path(args.out) if args.out else ROOT / "config.toml"
    text = render_config(a)
    if cfg_path.exists() and not args.force:
        print("%s already exists: not touching it (use --force to replace)" % cfg_path)
        # Build the vault from the config that stays active, not from new answers that were not saved.
        try:
            kept = C.load(cfg_path)
        except C.ConfigError as e:
            raise SystemExit("%s\nFix it, or rerun with --force to replace it." % e)
        for k, (sect, key) in {"name": ("user", "name"), "timezone": ("user", "timezone"),
                               "vault": ("paths", "vault"), "provider": ("models", "classifier_provider")}.items():
            v = kept.get(sect, {}).get(key)
            if v and v != a[k]:
                print("  using %s = %r from the existing config (you answered %r)" % (k, v, a[k]))
                a[k] = v
    elif args.dry_run:
        print("[dry-run] would write", cfg_path)
    else:
        if cfg_path.exists():
            shutil.copy2(cfg_path, str(cfg_path) + ".bak")
        cfg_path.write_text(text, encoding="utf-8")
        print("wrote", cfg_path)
    kit_rules = build_vault(a, args.dry_run)
    if kit_rules:
        print("\nYour vault already has its own CLAUDE.md, so the kit's rules are in CLAUDE.kit.md (yours is untouched).\n"
              "To turn them on, add this line at the top of your CLAUDE.md:  @CLAUDE.kit.md\n"
              "(Or type `start kit` in the kit folder and Claude offers to add it, with your yes.)")
    if a["provider"] != "offline":
        print("\nNext: save your %s key, never in a file. See docs/INSTALL.md, section 5 (Keys)." % a["provider"])
    print("\nNext: open the vault folder in Obsidian, then open the same folder in the Claude desktop app (Code tab) and type: start")
    return 0


if __name__ == "__main__":
    sys.exit(main())
