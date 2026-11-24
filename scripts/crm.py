#!/usr/bin/env python3
"""A small people module (CRM): one note per person in the vault's People/ folder, a rhythm for staying in touch.
  crm.py add "Name" [--tier 1-3] [--cadence DAYS] [--channel X]   make a person note (never overwrites)
  crm.py touch "Name" "what happened"                              set last_contact to today, add an interaction line
  crm.py due                                                       who is past their cadence, most overdue first
  crm.py list
Only what you would be fine with them reading. The tier and cadence are yours to set; the assistant does not change them.
"""
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cards, cli, config as C  # noqa: E402

FIELDS = ("name", "tier", "last_contact", "cadence_days", "next_action", "channel", "aliases", "origin")


def folder(cfg):
    return C.vault(cfg) / cfg["crm"]["dir"]


def read_person(path):
    text = path.read_text(encoding="utf-8")
    fm = {}
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip()
    return fm, text


def people(cfg):
    d = folder(cfg)
    if not d.is_dir():
        return []
    return [(p, read_person(p)[0]) for p in sorted(d.glob("*.md")) if p.name != "README.md"]


def safe_name(name):
    n = re.sub(r'[\\/:*?"<>|]', "", name).strip()
    if not n or n.startswith("."):
        raise SystemExit("that name cannot be a file name")
    return n


def find(cfg, name):
    low = name.lower()
    for p, fm in people(cfg):
        aliases = [a.strip().lower() for a in fm.get("aliases", "").strip("[]").split(",")]
        if p.stem.lower() == low or fm.get("name", "").lower() == low or low in aliases:
            return p
    return None


def days_overdue(fm, today):
    try:
        last = datetime.date.fromisoformat(fm.get("last_contact", ""))
    except ValueError:
        return None          # never contacted: not "overdue", listed separately
    cadence = int(fm.get("cadence_days") or 60)
    return (today - last).days - cadence


def cmd_add(cfg, a):
    name = safe_name(a.name)
    if find(cfg, name):
        print("already there:", name)
        return 0
    text = ("---\nname: %s\ntier: %d\nlast_contact: \ncadence_days: %d\nnext_action: none\nchannel: %s\naliases: []\norigin: self+ai\n---\n"
            "# %s\n\n## Interactions\n") % (name, a.tier, a.cadence or cfg["crm"]["default_cadence_days"], a.channel or "", name)
    p = cli.write_new(folder(cfg) / (name + ".md"), text, a.dry_run)
    print("person note:", p)
    return 0


def cmd_touch(cfg, a):
    p = find(cfg, a.name)
    if not p:
        print("no person named %r (try: crm.py add)" % a.name)
        return 1
    day = cards.today(cfg).isoformat()
    text = p.read_text(encoding="utf-8")
    if re.search(r"^last_contact:.*$", text, re.M):
        text = re.sub(r"^last_contact:.*$", "last_contact: " + day, text, count=1, flags=re.M)
    if "## Interactions" not in text:
        text = text.rstrip("\n") + "\n\n## Interactions\n"
    text = text.rstrip("\n") + "\n- %s %s\n" % (day, a.what.strip())
    if a.dry_run:
        print("[dry-run] would update", p)
    else:
        p.write_text(text, encoding="utf-8")
        print("updated", p.name)
    return 0


def cmd_due(cfg, a):
    today, rows, fresh = cards.today(cfg), [], []
    for p, fm in people(cfg):
        d = days_overdue(fm, today)
        (fresh if d is None else rows).append((d, fm.get("tier", "3"), p.stem, fm.get("next_action", "none")))
    rows = sorted([r for r in rows if r[0] > 0], key=lambda r: (r[1], -r[0]))
    for d, tier, name, nxt in rows:
        print("tier %s  %-24s %3d days overdue  next: %s" % (tier, name, d, nxt))
    for _, tier, name, _ in fresh:
        print("tier %s  %-24s never contacted" % (tier, name))
    if not rows and not fresh:
        print("nobody is overdue")
    return 0


def cmd_list(cfg, a):
    for p, fm in people(cfg):
        print("%-24s tier %s  last %s  every %s days" % (p.stem, fm.get("tier", "?"), fm.get("last_contact") or "-", fm.get("cadence_days", "?")))
    return 0


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add")
    s.add_argument("name")
    s.add_argument("--tier", type=int, choices=(1, 2, 3), default=2)
    s.add_argument("--cadence", type=int)
    s.add_argument("--channel")
    s = sub.add_parser("touch")
    s.add_argument("name")
    s.add_argument("what")
    sub.add_parser("due")
    sub.add_parser("list")
    args, cfg = cli.start(p, "crm", argv)
    return {"add": cmd_add, "touch": cmd_touch, "due": cmd_due, "list": cmd_list}[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
