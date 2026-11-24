#!/usr/bin/env python3
"""Gather the day into ONE markdown packet so the assistant reads one file instead of opening many.
No model, no network, standard library only. Writes <private_dir>/packets/<date> <kind>.md (it is rewritten on each run).
  day_packet.py morning     yesterday's and today's daily notes, NOW, open ledger rows, Inbox names, people due, cards waiting
  day_packet.py night       today's daily note (yesterday's if it is before 04:00), plus the same lists
  day_packet.py sunday      the last 7 daily notes (short), NOW, AREAS, open ledger rows, the same lists
Options: --date YYYY-MM-DD (act as if today were that day), --dry-run (print the packet, write nothing).
The packet holds your own notes, so it stays in your private folder (outside the vault, never synced). The assistant still
pulls your calendar and tasks from their own apps: those are not in the packet.
"""
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kitlib import cards, cli, config as C  # noqa: E402
import crm  # noqa: E402
import review  # noqa: E402

KINDS = ("morning", "night", "sunday")
NOTE_CHARS = 6000        # one daily note, cut here (the cut is said in the packet)
WEEK_NOTE_CHARS = 1500
NIGHT_BEFORE_HOUR = 4    # a "night" run before 04:00 closes the day before


def now(cfg):
    return C.now(cfg)


def clip(text, limit):
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n\n[cut here: %d more characters in the note]" % (len(text) - limit)


def read_file(path, limit=NOTE_CHARS):
    try:
        return clip(pathlib.Path(path).read_text(encoding="utf-8"), limit)
    except (OSError, UnicodeDecodeError):
        return None


def daily_note(cfg, day):
    """Daily/<date>.md, else the first Daily/<date>*.md that is not a brief."""
    d = C.vault(cfg) / "Daily"
    exact = d / ("%s.md" % day.isoformat())
    if exact.exists():
        return exact
    for p in sorted(d.glob("%s*.md" % day.isoformat())) if d.is_dir() else []:
        if not p.name.lower().startswith("brief"):
            return p
    return None


def open_ledger_rows(cfg):
    rows = []
    for page in cfg["ledger"]["pages"]:
        p = C.vault(cfg) / page
        text = read_file(p, 10 ** 6)
        if text is None:
            continue
        inside = False
        for line in text.splitlines():
            if re.match(r"^#{1,6}\s", line):
                inside = bool(re.match(r"^##\s+open\b", line, re.I))
                continue
            if inside and line.strip():
                rows.append(line.strip())
    return rows


def inbox_names(cfg):
    d = C.inbox(cfg)
    return sorted(p.name for p in d.iterdir() if p.is_file() and not p.name.startswith(".")) if d.is_dir() else []


def people_due(cfg, today):
    out = []
    for p, fm in crm.people(cfg):
        d = crm.days_overdue(fm, today)
        if d is None:
            out.append((fm.get("tier", "3"), 0, "%s (tier %s): never contacted" % (p.stem, fm.get("tier", "3"))))
        elif d > 0:
            out.append((fm.get("tier", "3"), -d, "%s (tier %s): %d days overdue, next: %s" % (p.stem, fm.get("tier", "3"), d, fm.get("next_action", "none"))))
    return [t for _, _, t in sorted(out)]


def section(title, body):
    return "## %s\n\n%s\n" % (title, body if body else "(nothing)")


def build(cfg, kind, today, hour=12):
    """Return the packet text. `today` is a date; `hour` is only used for the night rule."""
    focus = today
    if kind == "night" and hour < NIGHT_BEFORE_HOUR:
        focus = today - datetime.timedelta(days=1)
    parts = ["# %s packet for %s" % (kind, focus.isoformat()),
             "Made by scripts/day_packet.py (no model). Read this first; open other files only if something here is not enough. "
             "Calendar and tasks are not in here: pull them fresh.\n"]
    notes = []
    if kind == "morning":
        notes = [("Yesterday's daily note", focus - datetime.timedelta(days=1)), ("Today's daily note", focus)]
    elif kind == "night":
        notes = [("Today's daily note" if focus == today else "The day's daily note (it is past midnight)", focus)]
    for title, day in notes:
        p = daily_note(cfg, day)
        parts.append(section("%s (%s)" % (title, day.isoformat()), (("file: %s\n\n" % p.relative_to(C.vault(cfg)).as_posix()) + (read_file(p) or "")) if p else "no daily note for this day"))
    if kind == "sunday":
        week = []
        for i in range(6, -1, -1):
            day = focus - datetime.timedelta(days=i)
            p = daily_note(cfg, day)
            week.append("### %s\n%s" % (day.isoformat(), read_file(p, WEEK_NOTE_CHARS) if p else "no daily note"))
        parts.append(section("The last 7 daily notes (each cut short)", "\n\n".join(week)))
        parts.append(section("AREAS.md", read_file(C.vault(cfg) / "AREAS.md")))
    parts.append(section("NOW.md", read_file(C.vault(cfg) / "NOW.md")))
    rows = open_ledger_rows(cfg)
    parts.append(section("Open ledger rows (%d)" % len(rows), "\n".join(rows)))
    names = inbox_names(cfg)
    parts.append(section("Inbox, file names only (%d)" % len(names), "\n".join("- " + n for n in names)))
    due = people_due(cfg, focus)
    parts.append(section("People due (%d)" % len(due), "\n".join("- " + d for d in due)))
    waiting = review.pending(cfg)
    parts.append(section("Cards waiting for your review (%d)" % len(waiting),
                         "\n".join("- %s: %s (%s, confidence %.2f)" % (c["id"], c["action"], c["route"], c["confidence"]) for c in waiting[:15])))
    return "\n".join(parts).rstrip() + "\n"


def packet_path(cfg, day, kind):
    return C.private_dir(cfg) / "packets" / ("%s %s.md" % (day.isoformat(), kind))


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("kind", choices=KINDS)
    p.add_argument("--date", help="act as if today were this date (YYYY-MM-DD)")
    args, cfg = cli.start(p, None, argv)
    n = now(cfg)
    today = datetime.date.fromisoformat(args.date) if args.date else n.date()
    hour = 12 if args.date else n.hour
    text = build(cfg, args.kind, today, hour)
    if args.dry_run:
        print(text)
        print("[dry-run] would write", packet_path(cfg, today, args.kind))
        return 0
    out = packet_path(cfg, today, args.kind)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("packet written:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
