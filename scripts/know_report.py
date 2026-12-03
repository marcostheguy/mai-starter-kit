#!/usr/bin/env python3
"""The know layer's reports: where your data went, and that it was enough.
Names and counts only, never text.

  know_report.py day [YYYY-MM-DD] [--with-backfill]  summary line and per-project table
  know_report.py card ID                 one routing card as a markdown table
  know_report.py project NAME [--days N] [--write]  build cards newest first
  know_report.py hook                    write classes.json; print hook entries for settings.json
"""
import collections
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402
from kitlib import know, buildlog  # noqa: E402


def _parse_route_decision(val):
    """Parse a route_decision back to dict. New records store a dict;
    old records may have a repr string which we treat as unreadable (unknown)."""
    if not val:
        return None
    if isinstance(val, dict):
        return val
    # Old records: string value -> unreadable, count as unknown
    if isinstance(val, str):
        return {"destinations": [], "action": "unknown"}
    return None


def _read_hook_cards(cfg, day_str):
    """Read hook cards from private_dir/know/YYYY-MM-DD.jsonl. Returns (records, skipped)."""
    d = C.private_dir(cfg) / "know"
    p = d / ("%s.jsonl" % day_str)
    if not p.exists():
        return [], 0
    by_id = {}
    skipped = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            skipped += 1
            continue
        try:
            know.validate(rec)
        except know.KnowError:
            skipped += 1
            continue
        if "id" not in rec:
            skipped += 1
            continue
        by_id[rec["id"]] = rec
    return list(by_id.values()), skipped


def _read_backfill_cards(cfg, day_str):
    """Read backfill cards from private_dir/know/backfill/YYYY-MM-DD.jsonl."""
    d = C.private_dir(cfg) / "know" / "backfill"
    p = d / ("%s.jsonl" % day_str)
    if not p.exists():
        return [], 0
    by_id = {}
    skipped = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            skipped += 1
            continue
        try:
            know.validate(rec)
        except know.KnowError:
            skipped += 1
            continue
        if "id" not in rec:
            skipped += 1
            continue
        by_id[rec["id"]] = rec
    return list(by_id.values()), skipped


def _first_hook_time(cfg):
    """Earliest time of a live hook card (source='hook', NOT in backfill)."""
    d = C.private_dir(cfg) / "know"
    if not d.is_dir():
        return None
    earliest = None
    for f in sorted(d.glob("*.jsonl")):
        day_str = f.stem
        records, _ = _read_hook_cards(cfg, day_str)
        for r in records:
            if r.get("source") == "hook":
                t = r.get("time")
                if t and (earliest is None or t < earliest):
                    earliest = t
    return earliest


def cmd_day(cfg, day_str=None, with_backfill=False):
    """Print the day line and per-project table. Reads hook cards (same folder)
    and gateway cards together. Backfill cards only with --with-backfill."""
    if day_str is None:
        day_str = datetime.date.today().isoformat()

    # Read gateway cards
    try:
        gateway_records, gateway_skipped = know.read_day(cfg, day_str)
    except know.KnowError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2

    # Read hook cards (same folder, different source)
    hook_records, hook_skipped = _read_hook_cards(cfg, day_str)

    # Read backfill cards (only with --with-backfill)
    backfill_records = []
    backfill_skipped = 0
    if with_backfill:
        backfill_records, backfill_skipped = _read_backfill_cards(cfg, day_str)
        # Filter: only backfill cards before the first live hook card's time
        first_hook = _first_hook_time(cfg)
        if first_hook:
            backfill_records = [r for r in backfill_records
                                if r.get("time", "") < first_hook]

    # Merge: gateway + hook + backfill, latest per id wins
    all_records = list(gateway_records) + list(hook_records) + list(backfill_records)
    # Hook and gateway share the same file; only count skipped once
    total_skipped = max(gateway_skipped, hook_skipped) + backfill_skipped

    if not all_records:
        msg = "nothing recorded"
        if total_skipped > 0:
            msg += "\n%d unreadable line%s skipped" % (total_skipped, "s" if total_skipped != 1 else "")
        print(msg)
        return 0

    by_id = {}
    for r in all_records:
        by_id[r["id"]] = r
    records = list(by_id.values())

    print(know.day_line(records))

    # enforce=false: count cards where route_decision differs from real destinations/action
    enforce = cfg.get("know", {}).get("enforce", False)
    if not enforce:
        rcs = [r for r in records if r.get("type") == "routing_card"]
        would_count = 0
        for r in rcs:
            rd_str = r.get("route_decision")
            rd = _parse_route_decision(rd_str) if rd_str else None
            if not rd:
                continue
            real_dests = set(r.get("destinations") or [])
            real_action = r.get("action", "")
            rd_dests = set(rd.get("destinations") or [])
            rd_action = rd.get("action", "")
            if real_action != rd_action:
                would_count += 1
            elif real_dests != rd_dests:
                def kind_of(d):
                    if d == "hold":
                        return "hold"
                    if d.startswith("local:"):
                        return "local"
                    if d.startswith("cloud:"):
                        return "cloud"
                    return "other"
                real_kinds = {kind_of(d) for d in real_dests}
                rd_kinds = {kind_of(d) for d in rd_dests}
                if real_kinds != rd_kinds:
                    would_count += 1
        if would_count:
            print("would have held or moved %d calls" % would_count)

    if total_skipped > 0:
        print("%d unreadable line%s skipped" % (total_skipped, "s" if total_skipped != 1 else ""))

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
    """Print one routing card as markdown. Searches all days (gateway, hook, backfill)."""
    records, _ = know.read_all(cfg)
    # Also read hook cards from all days
    d = C.private_dir(cfg) / "know"
    if d.is_dir():
        for f in sorted(d.glob("*.jsonl")):
            hook_recs, _ = _read_hook_cards(cfg, f.stem)
            records.extend(hook_recs)
        # Backfill
        bf_dir = d / "backfill"
        if bf_dir.is_dir():
            for f in sorted(bf_dir.glob("*.jsonl")):
                bf_recs, _ = _read_backfill_cards(cfg, f.stem)
                records.extend(bf_recs)
    for rec in records:
        if rec["id"] == card_id and rec.get("type") == "routing_card":
            print(know.card_markdown(rec))
            return 0
    print("card %s not found" % card_id)
    return 1


def cmd_project(cfg, name, days, write):
    """Show build cards for a project, newest first, with linked routing cards."""
    if write:
        buildlog._write_project_log(cfg, name)
        safe = buildlog._safe_project_name(name)
        print("wrote %s" % (buildlog.log_dir(cfg) / "projects" / ("%s.md" % safe)))
        return 0

    bcs_all, _ = know.read_all(cfg, days)
    bcs = [r for r in bcs_all if r.get("type") == "build_card" and r.get("project") == name]
    if not bcs:
        print("no build cards for project %s" % buildlog._escape_md(name))
        return 0
    all_records, _ = know.read_all(cfg)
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
                    pc = rc.get("privacy_class", "?")
                    dests = rc.get("destinations", [])
                    dest_str = ", ".join(dests) if dests else "none"
                    print("  - %s: %s [%s] \u2192 %s" % (rid, task, pc, dest_str))
                else:
                    print("  - %s (not found)" % rid)
        review = bc.get("review")
        if review and review != "none":
            print("Review: %s" % review)
        tests = bc.get("tests")
        if tests and tests != "none":
            print("Tests: %s" % tests)
        minutes = bc.get("minutes_saved")
        if minutes is not None:
            print("Minutes saved: %d" % minutes)
        print()
    return 0


def cmd_hook(cfg):
    """Write classes.json and print hook entries for Claude Code settings.json.
    Never edits settings.json itself."""
    vault = C.vault(cfg)
    private = C.private_dir(cfg)
    know_dir = private / "know"
    know_dir.mkdir(parents=True, exist_ok=True)

    # (a) Write classes.json: vault-relative prefixes become absolute
    classes_cfg = cfg.get("know", {}).get("classes", {})
    classes_out = {}
    for prefix, cls in classes_cfg.items():
        norm_prefix = prefix.replace("\\", "/").rstrip("/")
        # If the prefix is already absolute (starts with / or ~ or a drive letter), keep it
        if pathlib.Path(norm_prefix).is_absolute() or norm_prefix.startswith("~"):
            resolved = str(pathlib.Path(norm_prefix).expanduser()).replace("\\", "/")
        else:
            resolved = str(vault / norm_prefix).replace("\\", "/")
        classes_out[resolved] = cls

    classes_path = know_dir / "classes.json"
    classes_path.write_text(json.dumps(classes_out, indent=2, ensure_ascii=False) + "\n")
    print("wrote %s" % classes_path, file=sys.stderr)

    # (b) Print the 7 hook entries as JSON for settings.json
    python_exe = sys.executable
    kit = pathlib.Path(__file__).resolve().parent.parent
    hook_script = kit / "scripts" / "know_hook.py"
    know_dir_arg = str(know_dir)

    # Quote paths that contain spaces
    def quote(p):
        s = str(p)
        return '"%s"' % s if " " in s else s

    events = ["PostToolUse", "PostToolUseFailure", "UserPromptSubmit",
              "Stop", "SubagentStop", "SessionStart", "SessionEnd"]
    # Claude Code's shape: each event holds a LIST of groups, each group a list of
    # "hooks"; tool events carry "matcher" on the group (matcher "*" = every tool).
    hooks = {}
    for evt in events:
        command = "%s -I -S %s --know-dir %s" % (
            quote(python_exe), quote(hook_script), quote(know_dir_arg))
        group = {"hooks": [{"type": "command", "command": command, "timeout": 5}]}
        if evt in ("PostToolUse", "PostToolUseFailure"):
            group = {"matcher": "*", "hooks": group["hooks"]}
        hooks[evt] = [group]

    print(json.dumps({"hooks": hooks}, indent=2))
    print("Merge these into the \"hooks\" section of ~/.claude/settings.json. "
          "Where an event is already listed there, add this group to its list "
          "instead of replacing it.", file=sys.stderr)

    # (c) Print the undo line
    off_file = know_dir / "OFF"
    print("", file=sys.stderr)
    print("To turn the hook off:  touch %s" % off_file, file=sys.stderr)
    print("                       (the line above can be pasted into Terminal)", file=sys.stderr)
    return 0


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    dp = sub.add_parser("day", help="one day's summary")
    dp.add_argument("date", nargs="?", help="YYYY-MM-DD, default today")
    dp.add_argument("--with-backfill", action="store_true",
                    help="include backfill cards (before first hook card)")
    cp = sub.add_parser("card", help="one routing card")
    cp.add_argument("id", help="card id")
    pp = sub.add_parser("project", help="build cards for a project")
    pp.add_argument("name", help="project name")
    pp.add_argument("--days", type=int, help="only the last N days")
    pp.add_argument("--write", action="store_true", help="write the project log page")
    sub.add_parser("hook", help="write classes.json and print hook entries")
    args, cfg = cli.start(p, None, argv)

    if args.cmd == "day":
        return cmd_day(cfg, args.date, getattr(args, "with_backfill", False))
    elif args.cmd == "card":
        return cmd_card(cfg, args.id)
    elif args.cmd == "project":
        return cmd_project(cfg, args.name, args.days, getattr(args, "write", False))
    elif args.cmd == "hook":
        return cmd_hook(cfg)
    else:
        # No subcommand: today's summary (read-only, so --dry-run is the same).
        return cmd_day(cfg, None)


if __name__ == "__main__":
    sys.exit(main())