#!/usr/bin/env python3
"""Backfill routing cards from old Claude Code chats. Reads Claude Code's own
transcripts (<src>/<project>/<session>.jsonl, one JSON record per line, plus the
subagent transcripts beside them) and writes one routing card per tool call and
per typed prompt to <know-dir>/backfill, dated to the original event in local
time. Cards carry bf: 1.

Reruns are byte-identical: each day file is rebuilt from the cards it already
holds plus this run's, merged by card id and sorted by time, then swapped in.
Lines that are not JSON, records of other shapes and records with no readable
time are skipped and counted. Typed prompts are a best guess: tool results,
notices and messages from other sessions are not counted as prompts.

The transcript format is Claude Code's and may change: after an app update, run
it once and read a card with `know_report.py card ID`.

Use: know_backfill.py [--src ~/.claude/projects] [--know-dir ~/.mai-know] [--out <know-dir>/backfill]
"""

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import sys

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR))
import know_hook  # noqa: E402

# Text that Claude Code or the app injects as a "user" record; none of it was typed.
_INJECTED_PREFIXES = ("<system-reminder>", "<task-notification>", "<local-command-",
                      "<cross-session-message", "<command-message>", "<command-name>")


def _know_dir_default():
    return os.path.join(os.path.expanduser("~"), ".mai-know")


def _is_temp_path(p):
    """Check if path is under a temp folder (for testing)."""
    p_str = str(pathlib.Path(p).resolve())
    tmp_dirs = ["/tmp", "/var/tmp", "/private/tmp", "/var/folders", "/private/var/folders"]
    if os.name == "nt":
        tmp_dirs = [os.environ.get("TEMP", ""), os.environ.get("TMP", "")]
    return any(p_str.startswith(td) for td in tmp_dirs if td)


def _is_allowed_out(out_dir, know_dir):
    """--out MUST be <know-dir>/backfill, or under a temp folder."""
    resolved = pathlib.Path(out_dir).resolve()
    expected = (pathlib.Path(know_dir).expanduser().resolve() / "backfill")
    if resolved == expected:
        return True
    if _is_temp_path(resolved):
        return True
    return False


def _make_card_id(seed):
    """Deterministic card ID from a stable seed (record uuid, or file position)."""
    return "rc-%s" % hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]


def _parse_time(event_time):
    """Event time as a naive LOCAL datetime, or None when missing or unreadable.
    Claude Code writes UTC stamps (...Z); they are converted to local time first,
    so an event at 21:00 in Toronto is filed under its own day, not tomorrow's.
    Naive stamps are taken as local already; numbers as epoch seconds or ms."""
    if event_time is None or event_time == "" or isinstance(event_time, bool):
        return None
    try:
        if isinstance(event_time, (int, float)):
            ts = float(event_time)
            if ts > 1e12:
                ts = ts / 1000.0
            return datetime.datetime.fromtimestamp(ts)
        dt = datetime.datetime.fromisoformat(str(event_time).strip().replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)  # can raise on Windows for odd years
    except (ValueError, OverflowError, OSError, TypeError):
        return None
    return dt


def _iter_records(path, stats):
    """Yield (line_idx, record) for every JSON object line of a .jsonl file."""
    try:
        f = open(path, "r", encoding="utf-8", errors="replace")
    except OSError:
        stats["unreadable files"] += 1
        return
    with f:
        for line_idx, line in enumerate(f):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                stats["bad lines"] += 1
                continue
            if isinstance(rec, dict):
                yield line_idx, rec


def _content(rec):
    msg = rec.get("message")
    return msg.get("content") if isinstance(msg, dict) else None


def _typed_text(content):
    """The text a person typed in a user record's content, or ''."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content
                 if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
        return "\n".join(parts).strip()
    return ""


def _is_typed_prompt(rec):
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
        return False
    if "toolUseResult" in rec:
        return False
    origin = rec.get("origin")
    if isinstance(origin, dict) and origin.get("kind") not in (None, "human"):
        return False
    text = _typed_text(_content(rec))
    return bool(text) and not text.startswith(_INJECTED_PREFIXES)


def _tool_uses(rec):
    if rec.get("type") != "assistant":
        return []
    content = _content(rec)
    if not isinstance(content, list):
        return []
    return [b for b in content
            if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("name"), str)]


def _card(card_id, dt, task, kind, inp, owner):
    return {
        "type": "routing_card",
        "id": card_id,
        "time": dt.isoformat(timespec="seconds"),
        "task": task[:40],
        "project": "unknown",
        "input": inp[:120] if isinstance(inp, str) and inp else "tool",
        "size": 0,
        "kind": kind,
        "privacy_class": "unknown",
        "class_source": "no_map",
        "held": {},
        "destinations": ["cloud:anthropic"],
        "places": 1,
        "action": "send",
        "owner": owner,
        "rung": 3,
        "confidence": 0.0,
        "tokens_in": None,
        "tokens_out": None,
        "cost": None,
        "build_card": None,
        "note": "",
        "authority": "unknown",
        "purpose": "",
        "derived_from": [],
        "source": "hook",
        "verification": "verified",
        "payload_hash": None,
        "route_decision": None,
        "bf": 1,
    }


def _cards_from_file(path, rel, stats):
    """Yield (day_str, card) for one transcript."""
    for line_idx, rec in _iter_records(path, stats):
        prompt = _is_typed_prompt(rec)
        tools = [] if prompt else _tool_uses(rec)
        if not prompt and not tools:
            continue
        dt = _parse_time(rec.get("timestamp"))
        if dt is None:
            stats["records with no time"] += 1
            continue
        uuid = rec.get("uuid") if isinstance(rec.get("uuid"), str) and rec.get("uuid") else None
        base = uuid or "%s:%d" % (rel, line_idx)
        sid = rec.get("sessionId")
        task = sid if isinstance(sid, str) and sid else path.stem
        if prompt:
            yield dt.date().isoformat(), _card(_make_card_id("p:" + base), dt, task,
                                               "message", "prompt", "user")
            continue
        for tool_idx, tu in enumerate(tools):
            name = tu["name"]
            tool_input = tu.get("input") if isinstance(tu.get("input"), (dict, str)) else {}
            inp = know_hook._input_for(name, tool_input, "unknown", None, "", {}) or "tool"
            yield dt.date().isoformat(), _card(_make_card_id("t:%s:%d" % (base, tool_idx)), dt, task,
                                               know_hook._kind_for(name), inp, "assistant")


def _write_day(day_file, new_lines):
    """Merge new cards into a day file by id, sorted by (time, id), swapped in atomically.
    new_lines: {card_id: (time, json_line)}."""
    merged = {}
    if day_file.exists():
        for line in day_file.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("id"), str):
                merged[rec["id"]] = (str(rec.get("time", "")), line)
    merged.update(new_lines)
    body = "\n".join(line for _, line in sorted(merged.values(), key=lambda v: (v[0], v[1]))) + "\n"
    tmp = day_file.with_name(day_file.name + ".tmp")
    tmp.write_text(body, encoding="utf-8")
    os.replace(str(tmp), str(day_file))


def backfill(src_dir, out_dir, know_dir=None, stats=None, dry_run=False):
    """Read every Claude Code transcript under src_dir, write backfill cards to
    out_dir. Returns the number of distinct cards this run produced."""
    if know_dir is None:
        know_dir = _know_dir_default()
    if stats is None:
        stats = {}
    for k in ("files", "unreadable files", "bad lines", "records with no time"):
        stats.setdefault(k, 0)

    src = pathlib.Path(src_dir).expanduser()
    if not src.is_dir():
        print("error: %s is not a directory" % src, file=sys.stderr)
        return 0

    out = pathlib.Path(out_dir).expanduser()
    out_resolved = out.resolve()
    by_day = {}
    for path in sorted(src.rglob("*.jsonl")):
        if out_resolved in path.resolve().parents:
            continue  # never read our own cards back in
        stats["files"] += 1
        rel = path.relative_to(src).as_posix()
        for day_str, card in _cards_from_file(path, rel, stats):
            line = json.dumps(card, ensure_ascii=False)
            by_day.setdefault(day_str, {})[card["id"]] = (card["time"], line)

    if dry_run:
        return sum(len(v) for v in by_day.values())
    if by_day:
        out.mkdir(parents=True, exist_ok=True)
    for day_str in sorted(by_day):
        _write_day(out / ("%s.jsonl" % day_str), by_day[day_str])
    return sum(len(v) for v in by_day.values())


def main():
    p = argparse.ArgumentParser(
        description="Backfill know-layer routing cards from old Claude Code chats"
    )
    p.add_argument(
        "--src", default="~/.claude/projects",
        help="source directory (default: ~/.claude/projects)"
    )
    p.add_argument(
        "--know-dir", default=_know_dir_default(),
        help="know directory (default: ~/.mai-know)"
    )
    p.add_argument(
        "--out",
        help="output directory (default: <know-dir>/backfill)"
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="read and count, write nothing"
    )
    args = p.parse_args()

    know_dir = os.path.expanduser(args.know_dir)
    default_out = os.path.join(know_dir, "backfill")

    if args.out:
        out = args.out
        if not _is_allowed_out(out, know_dir):
            print("error: --out must be %s/backfill or under a temp folder" % know_dir,
                  file=sys.stderr)
            return 2
    else:
        out = default_out

    stats = {}
    count = backfill(args.src, out, know_dir, stats, dry_run=args.dry_run)
    verb = "found for" if args.dry_run else "written to"
    prefix = "dry run, nothing written: " if args.dry_run else ""
    print("%s%d cards %s %s (from %d transcripts; skipped: %d bad lines, %d records with no time)"
          % (prefix, count, verb, out, stats["files"], stats["bad lines"], stats["records with no time"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
