"""The card: one record per captured item. Stored append-only in private_dir/router/cards.jsonl (latest line per id wins).

Fields: id, day, source, kind, route, action, owner, confidence, status, note
route  = one of ROUTES (ledger, todoist, calendar, wiki, drop)
status = routed | needs_review | kept | dropped
Nothing is ever sent from here: todoist and calendar are QUEUE files your Claude chat acts on after your yes.
"""
import datetime
import hashlib
import json
import pathlib
import re
import shutil

from . import cli, config as C

ROUTES = ("ledger", "todoist", "calendar", "wiki", "drop")
KINDS = ("task", "event", "idea", "reference", "note")
QUEUE_FILE = {"todoist": "Routed/to todoist.md", "calendar": "Routed/to calendar.md", "wiki": "Routed/to wiki.md"}

KEYWORDS = [  # the offline classifier: crude on purpose, low confidence, so a person looks
    ("calendar", "event", r"\b(meeting|appointment|at \d{1,2}(:\d\d)?\s?(am|pm)|tomorrow at|on (mon|tues|wednes|thurs|fri|satur|sun)day)\b"),
    ("todoist", "task", r"\b(todo|to-do|remind me|buy|call|email|book|pay|renew|submit)\b"),
    ("ledger", "task", r"\b(should|need to|must|project|plan to)\b"),
    ("wiki", "reference", r"\b(https?://|article|paper|book|read this|source)\b"),
]


def card_path(cfg):
    return C.private_dir(cfg) / "router" / "cards.jsonl"


def today(cfg):
    return C.now(cfg).date()


def make_id(day, text):
    return "c-%s-%s" % (day.strftime("%Y%m%d"), hashlib.sha1(text.encode("utf-8")).hexdigest()[:6])


def load_cards(cfg):
    p, out = card_path(cfg), {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    c = json.loads(line)
                    out[c["id"]] = c
                except (ValueError, KeyError):
                    continue
    return out


def save_card(cfg, card, dry=False):
    cli.append(card_path(cfg), json.dumps(card, ensure_ascii=False) + "\n", dry)


def offline_classify(text):
    low = text.lower()
    for route, kind, rx in KEYWORDS:
        if re.search(rx, low):
            return {"kind": kind, "route": route, "action": text.strip().splitlines()[0][:100],
                    "owner": "me", "confidence": 0.55}
    return {"kind": "note", "route": "wiki", "action": text.strip().splitlines()[0][:100] if text.strip() else "(empty)",
            "owner": "me", "confidence": 0.30}


def normalise(raw):
    """Validate a classifier's answer. Anything odd becomes confidence 0 (a person looks)."""
    route = raw.get("route") if raw.get("route") in ROUTES else "wiki"
    kind = raw.get("kind") if raw.get("kind") in KINDS else "note"
    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence", 0))))
    except (TypeError, ValueError):
        conf = 0.0
    if raw.get("route") not in ROUTES:
        conf = 0.0
    return {"kind": kind, "route": route, "action": str(raw.get("action", ""))[:200] or "(no action)",
            "owner": raw.get("owner") if raw.get("owner") in ("me", "assistant", "other") else "me", "confidence": round(conf, 2)}


def deliver(cfg, card, dry=False):
    """Write the card's proposed route to a local file. Returns a short description."""
    v, route = C.vault(cfg), card["route"]
    src = pathlib.Path(card["source"])
    line = "- %s %s (%s, card %s)\n" % (card["day"], card["action"], card["owner"], card["id"])
    if route == "ledger":
        cli.append_under(v / "LEDGER.md", "Open", line, dry)   # under Open: a row under Done reads as finished
    elif route in QUEUE_FILE:
        cli.append(v / QUEUE_FILE[route], line, dry)
    # the capture itself moves aside (never deleted)
    dest = v / cfg["paths"]["inbox"] / ("_dropped" if route == "drop" else "_processed")
    if dry:
        print("[dry-run] would move %s to %s" % (src.name, dest))
    elif src.exists():
        dest.mkdir(parents=True, exist_ok=True)
        target = dest / src.name
        n = 1
        while target.exists():
            n += 1
            target = dest / ("%s (%d)%s" % (src.stem, n, src.suffix))
        shutil.move(str(src), str(target))
    return "%s -> %s" % (card["id"], route)
