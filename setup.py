#!/usr/bin/env python3
"""Setup walk-through: asks a few questions, writes config.toml, builds your vault from vault-template/
and fills the blanks in your rulebook (CLAUDE.md), AREAS.md and NOW.md. Never overwrites a file that exists.

  python3 setup.py                        ask in the terminal
  python3 setup.py --answers file.json    no questions (for tests or a second machine)
  python3 setup.py --dry-run              show what would be written
"""
import argparse
import json
import os
import pathlib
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
    ("vault", "Where should your vault live? (a folder; it will be created)", "~/MyVault"),
    ("areas", "Your life areas, comma separated (3 to 8, e.g. Health, Work, Family, Money, Learning)", "Health, Work, Relationships, Money, Learning"),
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


def fill(text, a):
    areas = [x.strip() for x in a["areas"].split(",") if x.strip()]
    goals = [x.strip() for x in a["goals"].split(";") if x.strip()]
    rep = {
        "{{NAME}}": a["name"], "{{TIMEZONE}}": a["timezone"],
        "{{AREAS_LIST}}": "\n".join("- %s" % x for x in areas),
        "{{AREAS_TABLE}}": "\n".join("| %s | WARM | |" % x for x in areas),
        "{{GOALS_LIST}}": "\n".join("%d. %s" % (i, g) for i, g in enumerate(goals, 1)),
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def build_vault(a, dry):
    vault = pathlib.Path(C.expand(a["vault"]))
    made = skipped = 0
    for src in sorted((ROOT / "vault-template").rglob("*")):
        rel = src.relative_to(ROOT / "vault-template")
        dst = vault / rel
        if src.is_dir():
            if not dry:
                dst.mkdir(parents=True, exist_ok=True)
            continue
        if dst.exists():
            skipped += 1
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
    for d in ("Inbox/_processed", "Inbox/_dropped", "Review", "Routed"):
        if not dry:
            (vault / d).mkdir(parents=True, exist_ok=True)
    print("vault %s: %d files created, %d already there (left alone)" % (vault, made, skipped))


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
        print("Welcome. Five minutes, a few questions. Press Enter to accept the [default].\n")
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
    build_vault(a, args.dry_run)
    if a["provider"] != "offline":
        print("\nNext: save your %s key, never in a file. See docs/INSTALL.md, section 5 (Keys)." % a["provider"])
    print("\nNext: open the vault folder in Obsidian, then open the same folder in the Claude desktop app (Code tab) and type: start")
    return 0


if __name__ == "__main__":
    sys.exit(main())
