#!/usr/bin/env python3
"""Counts first: what your Claude chats held, from the copies chat_copy.py keeps. Chats per day, turns, asks spotted
(a message of yours that looks like a request), and how many look routed (the chat then touched a ledger, to-do list, calendar,
reminder or inbox). The counts are rough, rules only, and say so. Optional --model adds one short sentiment line per day from a model
on YOUR computer (kitlib/llm.py local tier; any other address is refused). Nothing is uploaded; the audit is written to
<private_dir>/chat_audit/ and contribute.py includes the counts only, never a chat line.
Use: chat_audit.py [--days N] [--model] [--dry-run]
"""
import collections
import datetime
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C, llm, privacy  # noqa: E402

ASK = re.compile(r"(\?\s*$|^\s*(please|can you|could you|would you|remind|add|make|write|send|schedule|book|set up|put|find|check|draft|build|create|fix|log|track|save|move|update|show|tell|list|summari[sz]e)\b|\bremind me\b|\bto-?do\b|\bdon't let me forget\b)", re.I | re.M)
ROUTE_TOOL = re.compile(r"todoist|calendar|remind|ledger|inbox", re.I)
ROUTE_PATH = re.compile(r"ledger|inbox|todo|daily", re.I)


def _text(c):
    if isinstance(c, list):
        return "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    return c if isinstance(c, str) else ""


def read_chat(path):
    """Returns {day: {"turns": n, "asks": n, "ask_text": [...]}} plus routing events (count) for one transcript."""
    days = collections.defaultdict(lambda: {"turns": 0, "asks": 0, "ask_text": []})
    routes = 0
    fallback = datetime.date.fromtimestamp(path.stat().st_mtime).isoformat()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if not isinstance(o, dict):
            continue
        role, msg = o.get("type"), o.get("message")
        msg = msg if isinstance(msg, dict) else {}
        day = str(o.get("timestamp") or "")[:10] or fallback
        if role == "assistant" and isinstance(msg.get("content"), list):
            for b in msg["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    blob = b.get("name", "") + " " + str((b.get("input") or {}).get("file_path", "")) if b.get("name") in ("Write", "Edit") else b.get("name", "")
                    if ROUTE_TOOL.search(blob) or (b.get("name") in ("Write", "Edit") and ROUTE_PATH.search(blob)):
                        routes += 1
        if role not in ("user", "assistant"):
            continue
        t = _text(msg.get("content")).strip()
        if not t:
            continue
        d = days[day]
        d["turns"] += 1
        if role == "user" and not t.startswith("<") and ASK.search(t):
            d["asks"] += 1
            d["ask_text"].append(t[:300])
    return days, routes


def audit(src, days_back=None):
    cutoff = (datetime.date.today() - datetime.timedelta(days=days_back)).isoformat() if days_back else ""
    per_day = collections.defaultdict(lambda: {"chats": 0, "turns": 0, "asks": 0, "routed": 0, "ask_text": []})
    for f in sorted(pathlib.Path(src).rglob("*.jsonl")):
        days, routes = read_chat(f)
        asks_total = sum(d["asks"] for d in days.values()) or 0
        left = min(routes, asks_total)          # a chat's routing events cover at most as many asks as it had
        for day, d in sorted(days.items()):
            if day < cutoff:
                continue
            r = per_day[day]
            r["chats"] += 1
            r["turns"] += d["turns"]
            r["asks"] += d["asks"]
            take = min(left, d["asks"])
            r["routed"] += take
            left -= take
            r["ask_text"] += d["ask_text"]
    return per_day


def sentiment_line(cfg, texts):
    """One short line from a LOCAL model about a day's asks. Skips anything the health filter flags."""
    safe = [t for t in texts if not any(f["category"] == "health" for f in privacy.scan(cfg, t))][:12]
    if not safe:
        return ""
    try:
        lines = (llm.chat_local(cfg, "Reply with one short line: the overall mood of these messages (calm, rushed, frustrated, excited...) and why.",
                                "\n".join("- " + t for t in safe), task="chat_audit", kind="message", authority="mixed") or "").strip().splitlines()
        return lines[0][:200].replace("|", "/") if lines else ""
    except llm.LLMError as e:
        return "(local model unavailable: %s)" % str(e)[:80]


def summary_counts(per_day):
    """Counts only (no text), safe for contribute.py."""
    return {"days with chats": len(per_day), "chats": sum(r["chats"] for r in per_day.values()), "turns": sum(r["turns"] for r in per_day.values()),
            "asks spotted": sum(r["asks"] for r in per_day.values()), "asks that look routed": sum(r["routed"] for r in per_day.values())}


def render(per_day, sentiments=None):
    sentiments = sentiments or {}
    rows = ["| day | chats | turns | asks | look routed |%s" % (" mood |" if sentiments else ""),
            "|---|---|---|---|---|%s" % ("---|" if sentiments else "")]
    for day in sorted(per_day):
        r = per_day[day]
        rows.append("| %s | %d | %d | %d | %d |%s" % (day, r["chats"], r["turns"], r["asks"], r["routed"], (" %s |" % sentiments.get(day, "")) if sentiments else ""))
    s = summary_counts(per_day)
    return "# Chat audit\n\nRough counts from rules (an ask is a message that looks like a request; routed means the chat then touched a ledger, to-do list, calendar, reminder or inbox). Check a few by eye before trusting them.\n\n" + \
        "\n".join(rows) + "\n\n" + ", ".join("%s: %d" % kv for kv in s.items()) + "\n"


def latest_counts(cfg):
    """Counts from the last audit file, or None if none was run."""
    try:
        return json.loads((C.private_dir(cfg) / "chat_audit" / "counts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("--days", type=int, help="only the last N days")
    p.add_argument("--model", action="store_true", help="add a mood line per day from a model on your own computer")
    args, cfg = cli.start(p, None, argv)
    src = C.private_dir(cfg) / "chat_copy" / "raw"
    if not src.is_dir():
        print("no chat copies at %s. Run scripts/chat_copy.py first." % src)
        return 0
    per_day = audit(src, args.days)
    sent = {d: sentiment_line(cfg, r["ask_text"]) for d, r in sorted(per_day.items())} if args.model and not args.dry_run else {}
    text = render(per_day, sent)
    print(text)
    if args.dry_run:
        print("[dry-run] nothing written")
        return 0
    out = C.private_dir(cfg) / "chat_audit"
    out.mkdir(parents=True, exist_ok=True)
    (out / "chat audit.md").write_text(text, encoding="utf-8")
    (out / "counts.json").write_text(json.dumps(summary_counts(per_day)), encoding="utf-8")
    print("written to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
