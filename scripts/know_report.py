#!/usr/bin/env python3
"""The know layer's reports: where your data went, and that it was enough.
Names and counts only, never text.

  know_report.py day [YYYY-MM-DD]       summary line and per-project table
  know_report.py card ID                 one routing card as a markdown table
  know_report.py project NAME [--days N] build cards newest first, with linked routing cards
"""
import collections
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402
from kitlib import know  # noqa: E402


def cmd_day(cfg, day_str=None):
    """Print the day line and per-project table."""
    if day_str is None:
        day_str = datetime.date.today().isoformat()
    try:
        records, skipped = know.read_day(cfg, day_str)
    except know.KnowError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if not records:
        msg = "nothing recorded"
        if skipped > 0:
            msg += "\n%d unreadable line%s skipped" % (skipped, "s" if skipped != 1 else "")
        print(msg)
        return 0
    print(know.day_line(records))
    if skipped > 0:
        print("%d unreadable line%s skipped" % (skipped, "s" if skipped != 1 else ""))

    # Per-project table
    rcs = [r for r in records if r.get("type") == "routing_card"]
    if rcs:
        proj = collections.defaultdict(lambda: {"tasks": 0, "cards": 0, "held": {}, "tokens_in": 0, "tokens_out": 0, "cost": 0.0})
        for r in rcs:
            p = r.get("project", "none") or "none"
            proj[p]["cards"] += 1
            if r.get("task"):
                proj[p]["tasks"] += 1
            for cat, n in (r.get("held") or {}).items():
                proj[p]["held"][cat] = proj[p]["held"].get(cat, 0) + n
            for k in ("tokens_in", "tokens_out"):
                v = r.get(k)
                if isinstance(v, (int, float)):
                    proj[p][k] += v
            v = r.get("cost")
            if isinstance(v, (int, float)):
                proj[p]["cost"] += v
        print("\n| Project | Tasks | Routing cards | Held | Tokens in | Tokens out | Cost |")
        print("|---------|-------|---------------|------|-----------|------------|------|")
        for p in sorted(proj):
            d = proj[p]
            held_str = ", ".join("%s: %d" % (k, v) for k, v in sorted(d["held"].items())) or "none"
            cost_str = ("$%.4f" % d["cost"]) if d["cost"] else "\u2014"
            print("| %s | %d | %d | %s | %d | %d | %s |" % (
                p, d["tasks"], d["cards"], held_str, d["tokens_in"], d["tokens_out"], cost_str))
    return 0


def cmd_card(cfg, card_id):
    """Print one routing card as markdown. Searches all days."""
    records, _ = know.read_all(cfg)
    for rec in records:
        if rec["id"] == card_id and rec.get("type") == "routing_card":
            print(know.card_markdown(rec))
            return 0
    print("card %s not found" % card_id)
    return 1


def cmd_project(cfg, name, days):
    """Show build cards for a project, newest first, with linked routing cards.
    Build cards are fetched from the days window; linked routing cards are looked up
    across all days."""
    # Build cards from the window
    bcs_all, _ = know.read_all(cfg, days)
    bcs = [r for r in bcs_all if r.get("type") == "build_card" and r.get("project") == name]
    if not bcs:
        print("no build cards for project %s" % name)
        return 0
    # Linked routing cards from all days
    all_records, _ = know.read_all(cfg)
    # newest first
    bcs.sort(key=lambda r: r.get("time", ""), reverse=True)
    for bc in bcs:
        print("### %s \u2014 %s" % (bc.get("step", "(no step)"), bc.get("time", "")[:16]))
        why = bc.get("why")
        if why and why != "none":
            print("Why: %s" % why)
        files = bc.get("files")
        if files:
            print("Files: %s" % ", ".join(files))
        diag = bc.get("diagram")
        if diag and diag != "none":
            print("Diagram: %s" % diag)
        rc_ids = bc.get("routing_cards") or []
        if rc_ids:
            print("Linked routing cards:")
            for rid in rc_ids:
                rc = next((r for r in all_records if r["id"] == rid), None)
                if rc:
                    task = rc.get("task", "?")
                    dests = rc.get("destinations", [])
                    dest_str = ", ".join(dests) if dests else "none"
                    print("  - %s: %s \u2192 %s" % (rid, task, dest_str))
                else:
                    print("  - %s (not found)" % rid)
        review = bc.get("review")
        if review and review != "none":
            print("Review: %s" % review)
        tests = bc.get("tests")
        if tests and tests != "none":
            print("Tests: %s" % tests)
        print()
    return 0


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    dp = sub.add_parser("day", help="one day's summary")
    dp.add_argument("date", nargs="?", help="YYYY-MM-DD, default today")
    cp = sub.add_parser("card", help="one routing card")
    cp.add_argument("id", help="card id")
    pp = sub.add_parser("project", help="build cards for a project")
    pp.add_argument("name", help="project name")
    pp.add_argument("--days", type=int, help="only the last N days")
    args, cfg = cli.start(p, None, argv)

    if args.cmd == "day":
        return cmd_day(cfg, args.date)
    elif args.cmd == "card":
        return cmd_card(cfg, args.id)
    elif args.cmd == "project":
        return cmd_project(cfg, args.name, args.days)
    else:
        p.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())