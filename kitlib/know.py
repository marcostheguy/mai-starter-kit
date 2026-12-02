"""The know layer: lets you know where your data went and that it was enough.
Routing cards per input step, build cards per work step, a receipt per task;
names and counts only, never text. Stored append-only in private_dir/know/YYYY-MM-DD.jsonl.

Free-text fields (task, note, step, why, review, tests, still_needed, skipped reasons)
are scanned with the privacy gate before writing, so an assistant line that says
"the user's blood pressure is 120/80" will be caught and the record held.
"""

import datetime
import hmac
import json
import os
import pathlib
import random
import re
import secrets

from . import config as C

FORBIDDEN_KEYS = {"text", "content", "body", "prompt", "message", "transcript"}
KINDS = {"note", "file", "message", "voice", "web", "code", "other"}
PRIVACY_CLASSES = {"public", "personal", "health", "never", "unknown"}
CLASS_SOURCES = {"provenance", "content", "default", "inherited"}
ACTIONS = {"now", "queue", "send", "hold"}
OWNERS = {"user", "assistant"}
RUNGS = {0, 1, 2, 3, None}
AUTHORITIES = {"self", "third_party", "mixed", "unknown"}
SOURCES = {"gateway", "hook", "assistant"}
VERIFICATIONS = {"verified", "partial", "unknown"}

STRING_CAPS = {
    "input": 120, "note": 80, "step": 160, "why": 200,
    "purpose": 40,
}
DEFAULT_CAP = 120

STRICTNESS = {"never": 4, "health": 3, "personal": 2, "unknown": 1, "public": 0}

ROUTE_DEFAULTS = {
    "public": "cloud",
    "personal": "local",
    "health": "none",
    "never": "none",
    "unknown": "local",
}

_VALID_ROUTE_VALUES = {"cloud", "local", "none"}

_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")



class KnowError(Exception):
    """Raised when a know-layer record fails validation."""
    pass


def _hex(n=4):
    return "".join(random.choice("0123456789abcdef") for _ in range(n))


def new_id(prefix, now=None):
    """Return an id like rc-20261130-143025-a3f2."""
    t = now or datetime.datetime.now()
    return "%s-%s-%s" % (prefix, t.strftime("%Y%m%d-%H%M%S"), _hex())


def _walk_forbidden(obj, path=""):
    """Yield (key_path, key_name) for any forbidden key found anywhere in nested dicts/lists."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in FORBIDDEN_KEYS:
                yield (path + "." + k if path else k, k)
            if isinstance(v, (dict, list)):
                yield from _walk_forbidden(v, path + "." + k if path else k)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, (dict, list)):
                yield from _walk_forbidden(item, "%s[%d]" % (path, i))


def _cap_for(field_name):
    return STRING_CAPS.get(field_name, DEFAULT_CAP)


def _check_strings(obj, path=""):
    """Validate string lengths. Yields error messages."""
    if isinstance(obj, str):
        cap = _cap_for(path.rsplit(".", 1)[-1] if "." in path else path)
        if len(obj) > cap:
            yield "string at %s is %d chars, cap is %d" % (path or "(root)", len(obj), cap)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            new_path = path + "." + k if path else k
            if isinstance(v, str):
                cap = _cap_for(k)
                if len(v) > cap:
                    yield "string %s is %d chars, cap is %d" % (new_path, len(v), cap)
            elif isinstance(v, (dict, list)):
                yield from _check_strings(v, new_path)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, str):
                cap = _cap_for(path.rsplit(".", 1)[-1] if "." in path else path)
                if len(item) > cap:
                    yield "string %s[%d] is %d chars, cap is %d" % (path, i, len(item), cap)
            elif isinstance(item, (dict, list)):
                yield from _check_strings(item, "%s[%d]" % (path, i))


def _scan_one(cfg, value):
    """Run privacy.scan on a single string value. Returns (replacement_value, held_dict)."""
    if not isinstance(value, str) or not value:
        return value, {}
    from . import privacy
    findings = privacy.scan(cfg, value)
    if not findings:
        return value, {}
    cats = sorted({f["category"] for f in findings})
    held = {}
    for f in findings:
        held[f["category"]] = held.get(f["category"], 0) + f["count"]
    return "[held: %s]" % ", ".join(cats), held


# Keys whose string values should NOT be scanned (identifiers, not content)
_SCAN_SKIP_KEYS = {"id", "type", "time", "started", "ended", "payload_hash"}
# Keys whose values are record ids (single string or list of strings) — skip entirely
_ID_LIST_KEYS = {"cards", "routing_cards", "derived_from", "build_card"}


def _scan_all_strings(cfg, record):
    """Walk the entire record recursively and scan every string value with privacy.scan.
    Skips id-like keys and record-id fields. Returns the updated held dict."""
    held = dict(record.get("held") or {})

    def walk(obj, parent_key=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in _SCAN_SKIP_KEYS:
                    continue
                if k in _ID_LIST_KEYS:
                    continue
                if isinstance(v, str):
                    repl, h = _scan_one(cfg, v)
                    obj[k] = repl
                    for cat, n in h.items():
                        held[cat] = held.get(cat, 0) + n
                elif isinstance(v, (dict, list)):
                    walk(v, k)
        elif isinstance(obj, list):
            if parent_key in _ID_LIST_KEYS:
                return
            for i, item in enumerate(obj):
                if isinstance(item, str):
                    repl, h = _scan_one(cfg, item)
                    obj[i] = repl
                    for cat, n in h.items():
                        held[cat] = held.get(cat, 0) + n
                elif isinstance(item, (dict, list)):
                    walk(item, parent_key)

    walk(record)
    return held


def validate(record):
    """Raise KnowError if the record violates any safety rule. Returns the record on success."""
    # 1. Forbidden keys anywhere (case-insensitive)
    for key_path, key_name in _walk_forbidden(record):
        raise KnowError("forbidden key %r found at %s" % (key_name, key_path))

    # 2. String length caps
    for err in _check_strings(record):
        raise KnowError(err)

    # 3. Enum fields
    rtype = record.get("type")
    if rtype == "routing_card":
        if record.get("kind") not in KINDS:
            raise KnowError("kind %r not in %s" % (record.get("kind"), KINDS))
        if record.get("privacy_class") not in PRIVACY_CLASSES:
            raise KnowError("privacy_class %r not in %s" % (record.get("privacy_class"), PRIVACY_CLASSES))
        if record.get("class_source") not in CLASS_SOURCES:
            raise KnowError("class_source %r not in %s" % (record.get("class_source"), CLASS_SOURCES))
        if record.get("action") not in ACTIONS:
            raise KnowError("action %r not in %s" % (record.get("action"), ACTIONS))
        if record.get("owner") not in OWNERS:
            raise KnowError("owner %r not in %s" % (record.get("owner"), OWNERS))
        if record.get("rung") not in RUNGS:
            raise KnowError("rung %r not in %s" % (record.get("rung"), RUNGS))
        if record.get("places") != len(record.get("destinations") or []):
            raise KnowError("places %r != len(destinations) %d" % (record.get("places"), len(record.get("destinations") or [])))
        if record.get("authority") not in AUTHORITIES:
            raise KnowError("authority %r not in %s" % (record.get("authority"), AUTHORITIES))
        if record.get("source") not in SOURCES:
            raise KnowError("source %r not in %s" % (record.get("source"), SOURCES))
        rd = record.get("route_decision")
        if rd is not None and not (isinstance(rd, dict) and set(rd) <= {"action", "destinations"}):
            raise KnowError("route_decision must be a dict with action and destinations, or None")
        if record.get("verification") not in VERIFICATIONS:
            raise KnowError("verification %r not in %s" % (record.get("verification"), VERIFICATIONS))
        # derived_from: list of strings that look like rc- ids
        df = record.get("derived_from")
        if not isinstance(df, list):
            raise KnowError("derived_from must be a list, got %s" % type(df).__name__)
        for did in df:
            if not isinstance(did, str) or not did.startswith("rc-"):
                raise KnowError("derived_from entry %r does not look like an rc- id" % did)

    return record


def _now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")


def routing_card(**fields):
    """Return a routing card dict with defaults, id and time computed. Validated."""
    now = _now_iso()
    card = {
        "type": "routing_card",
        "id": fields.pop("id", None) or new_id("rc"),
        "time": fields.pop("time", None) or now,
        "task": fields.pop("task", ""),
        "project": fields.pop("project", "none"),
        "input": fields.pop("input", ""),
        "size": fields.pop("size", 0),
        "kind": fields.pop("kind", "note"),
        "privacy_class": fields.pop("privacy_class", "unknown"),
        "class_source": fields.pop("class_source", "default"),
        "held": fields.pop("held", {}),
        "destinations": fields.pop("destinations", []),
        "places": 0,
        "action": fields.pop("action", "hold"),
        "owner": fields.pop("owner", "user"),
        "rung": fields.pop("rung", None),
        "confidence": fields.pop("confidence", None),
        "tokens_in": fields.pop("tokens_in", None),
        "tokens_out": fields.pop("tokens_out", None),
        "cost": fields.pop("cost", None),
        "build_card": fields.pop("build_card", None),
        "note": fields.pop("note", ""),
        # Block 2 fields
        "authority": fields.pop("authority", "unknown"),
        "purpose": fields.pop("purpose", ""),
        "derived_from": fields.pop("derived_from", []),
        "source": fields.pop("source", "assistant"),
        "verification": fields.pop("verification", "unknown"),
        "payload_hash": fields.pop("payload_hash", None),
        "route_decision": fields.pop("route_decision", None),
    }
    card["places"] = len(card["destinations"])
    if fields:
        raise KnowError("unknown fields: %s" % list(fields.keys()))
    validate(card)
    return card


def build_card(**fields):
    """Return a build card dict with defaults, id and time computed. Validated."""
    now = _now_iso()
    card = {
        "type": "build_card",
        "id": fields.pop("id", None) or new_id("bc"),
        "time": fields.pop("time", None) or now,
        "project": fields.pop("project", "none"),
        "step": fields.pop("step", ""),
        "why": fields.pop("why", ""),
        "files": fields.pop("files", []),
        "diagram": fields.pop("diagram", "none"),
        "routing_cards": fields.pop("routing_cards", []),
        "review": fields.pop("review", "none"),
        "tests": fields.pop("tests", "none"),
        "held": fields.pop("held", {}),
        "minutes_saved": fields.pop("minutes_saved", None),
    }
    if fields:
        raise KnowError("unknown fields: %s" % list(fields.keys()))
    validate(card)
    return card


def receipt(**fields):
    """Return a receipt dict with defaults, id and time computed. Validated."""
    started = fields.pop("started", None) or _now_iso()
    ended = fields.pop("ended", None) or _now_iso()
    cards_data = fields.pop("cards_data", None)
    rec = {
        "type": "receipt",
        "id": fields.pop("id", None) or new_id("rx"),
        "task": fields.pop("task", ""),
        "started": started,
        "ended": ended,
        "cards": fields.pop("cards", []),
        "coverage": fields.pop("coverage", {"searched": [], "found": 0, "used": 0, "skipped": []}),
        "still_needed": fields.pop("still_needed", []),
        "totals": {},
        "held": fields.pop("held", {}),
        "verification": fields.pop("verification", None),
        "minutes_saved": fields.pop("minutes_saved", None),
    }
    # Compute verification from cards_data; caller-supplied value is ignored
    if cards_data is not None:
        if not cards_data:
            rec["verification"] = "unknown"
        elif all(c.get("source") == "gateway" and c.get("verification") == "verified" for c in cards_data):
            rec["verification"] = "verified"
        else:
            rec["verification"] = "partial"
    else:
        rec["verification"] = "unknown"
    if fields:
        raise KnowError("unknown fields: %s" % list(fields.keys()))
    validate(rec)
    return rec


def _day_path(cfg, day):
    """Path to the know layer file for a given day (date or string).
    day must be a datetime.date or a YYYY-MM-DD string. Raises KnowError on invalid input."""
    if isinstance(day, datetime.date):
        day = day.isoformat()
    day_str = str(day)[:10]
    if not _DAY_RE.match(day_str):
        raise KnowError("invalid day %r, expected YYYY-MM-DD" % day_str)
    try:
        datetime.date.fromisoformat(day_str)
    except ValueError:
        raise KnowError("invalid day %r, expected YYYY-MM-DD" % day_str)
    return C.private_dir(cfg) / "know" / ("%s.jsonl" % day_str)


def write(cfg, record):
    """Append a record to today's file. Create folders as needed. Return the id."""
    held = _scan_all_strings(cfg, record)
    if held:
        record["held"] = held
    elif "held" not in record:
        record["held"] = {}
    validate(record)
    day = datetime.date.today()
    p = _day_path(cfg, day)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record["id"]


def read_day(cfg, day):
    """Return (records, skipped) for a given day. Latest line per id wins.
    skipped is the count of lines that were unreadable or failed validate()."""
    p = _day_path(cfg, day)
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
            validate(rec)
        except KnowError:
            skipped += 1
            continue
        # Still need an id to deduplicate
        if "id" not in rec:
            skipped += 1
            continue
        by_id[rec["id"]] = rec
    return list(by_id.values()), skipped


def read_all(cfg, days=None):
    """Read every day file (or the last N days). Latest line per id wins ACROSS days
    (later day wins; within a day, later line wins as read_day already ensures).
    Returns (records, total_skipped)."""
    d = C.private_dir(cfg) / "know"
    if not d.is_dir():
        return [], 0
    cutoff = None
    if days is not None:
        cutoff = (datetime.date.today() - datetime.timedelta(days=days - 1)).isoformat()
    all_by_id = {}
    total_skipped = 0
    for f in sorted(d.glob("*.jsonl")):
        day_str = f.stem
        if cutoff and day_str < cutoff:
            continue
        records, skipped = read_day(cfg, day_str)
        total_skipped += skipped
        for rec in records:
            all_by_id[rec["id"]] = rec
    return list(all_by_id.values()), total_skipped


def _find(cfg, record_id):
    """Find the latest version of a record across all know files. Returns (record, day_path) or (None, None)."""
    d = C.private_dir(cfg) / "know"
    if not d.is_dir():
        return None, None
    latest, latest_path = None, None
    for f in sorted(d.glob("*.jsonl")):
        records, _ = read_day(cfg, f.stem)
        for rec in records:
            if rec["id"] == record_id:
                latest = rec
                latest_path = f
    return latest, latest_path


def link(cfg, build_card_id, rc_ids):
    """Link a build card to routing cards: append updated versions to today's file.
    Raises KnowError if any id is unknown. When a routing card already points to a
    different build card, the old build card is updated to remove that id."""
    bc, _ = _find(cfg, build_card_id)
    if bc is None:
        raise KnowError("build card %s not found" % build_card_id)
    existing = set(bc.get("routing_cards") or [])
    new_ids = [rid for rid in rc_ids if rid not in existing]
    if not new_ids:
        return bc["id"]

    for rid in rc_ids:
        rc, _ = _find(cfg, rid)
        if rc is None:
            raise KnowError("routing card %s not found" % rid)
        # If this rc already points to a different build card, update the old one
        old_bc_id = rc.get("build_card")
        if old_bc_id and old_bc_id != build_card_id:
            old_bc, _ = _find(cfg, old_bc_id)
            if old_bc is not None:
                old_rcs = old_bc.get("routing_cards") or []
                if rid in old_rcs:
                    old_bc["routing_cards"] = sorted(r for r in old_rcs if r != rid)
                    write(cfg, old_bc)
        rc["build_card"] = build_card_id
        write(cfg, rc)

    bc["routing_cards"] = sorted(set(bc.get("routing_cards") or []) | set(rc_ids))
    write(cfg, bc)
    return bc["id"]


def totals(cards):
    """Aggregate stats from a list of routing cards."""
    out = {
        "by_class": {},
        "by_destination": {},
        "held": {},
        "tokens_in": 0,
        "tokens_out": 0,
        "cost": 0.0,
    }
    for c in cards:
        if c.get("type") != "routing_card":
            continue
        pc = c.get("privacy_class", "unknown")
        out["by_class"][pc] = out["by_class"].get(pc, 0) + 1
        for dest in c.get("destinations") or []:
            out["by_destination"][dest] = out["by_destination"].get(dest, 0) + 1
        for cat, n in (c.get("held") or {}).items():
            out["held"][cat] = out["held"].get(cat, 0) + n
        for k in ("tokens_in", "tokens_out"):
            v = c.get(k)
            if isinstance(v, (int, float)):
                out[k] += v
        v = c.get("cost")
        if isinstance(v, (int, float)):
            out["cost"] += v
    return out


def strictest(*classes):
    """Return the strictest privacy class from the given list. Uses STRICTNESS order.
    Unknown classes are treated as personal (fail closed)."""
    if not classes:
        return "unknown"
    default_score = STRICTNESS.get("personal", 2)
    best = classes[0] if classes[0] in STRICTNESS else "personal"
    best_score = STRICTNESS.get(classes[0], default_score)
    for c in classes[1:]:
        s = STRICTNESS.get(c, default_score)
        if s > best_score:
            best = c if c in STRICTNESS else "personal"
            best_score = s
    return best


def classify(cfg, path=None, findings=None, authority=None, parents=None):
    """Return (privacy_class, class_source) from provenance, content or default.
    Provenance wins unless content finds something stricter.
    authority: 'third_party' or 'mixed' can never be 'public' (raised to 'personal').
    parents: list of routing card dicts; result is at least as strict as the strictest parent."""
    classes_cfg = cfg.get("know", {}).get("classes", {})
    default_class = cfg.get("know", {}).get("default_class", "personal")

    prov_class = None
    if path and classes_cfg:
        # longest matching prefix wins, matching by path segments, case-blind
        norm_path = str(path).replace("\\", "/").lower()
        best = ""
        for prefix, cls in classes_cfg.items():
            norm_prefix = prefix.replace("\\", "/").rstrip("/").lower()
            # Match only when path equals prefix or starts with prefix + "/"
            if norm_path == norm_prefix or norm_path.startswith(norm_prefix + "/"):
                if len(norm_prefix) > len(best):
                    best = norm_prefix
                    prov_class = cls
        if prov_class is not None and prov_class not in PRIVACY_CLASSES:
            raise KnowError("invalid class %r for prefix %r" % (prov_class, best))

    content_class = None
    if findings:
        cats = {f["category"] for f in findings}
        if "never_send" in cats or "id_number" in cats:
            content_class = "never"
        elif "health" in cats:
            content_class = "health"
        elif "contact" in cats:
            content_class = "personal"

    # Provenance wins over default; content wins only when stricter
    best_class = prov_class or default_class
    best_source = "provenance" if prov_class else "default"
    if content_class and STRICTNESS.get(content_class, 0) > STRICTNESS.get(best_class, 0):
        best_class, best_source = content_class, "content"

    # Authority rule: third_party or mixed can never be public
    if authority in ("third_party", "mixed") and best_class == "public":
        best_class = "personal"

    # Parents rule: inherit strictness from parent cards
    if parents:
        parent_classes = [p.get("privacy_class", "unknown") for p in parents]
        parent_strictest = strictest(*parent_classes)
        if STRICTNESS.get(parent_strictest, 0) > STRICTNESS.get(best_class, 0):
            best_class = parent_strictest
            best_source = "inherited"

    return best_class, best_source


def _payload_key_path(cfg):
    return C.private_dir(cfg) / "know" / ".key"


def _load_or_create_payload_key(cfg):
    """Load the HMAC key for payload hashes, or create it on first use.
    Returns the raw bytes key (32 bytes from hex). Raises KnowError on bad key file."""
    p = _payload_key_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    # Try exclusive create first
    try:
        raw = secrets.token_hex(32)
        fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.write(fd, raw.encode())
        finally:
            os.close(fd)
        return bytes.fromhex(raw)
    except FileExistsError:
        pass
    # Read existing key
    hex_key = p.read_text(encoding="utf-8").strip()
    if len(hex_key) != 64 or not all(c in "0123456789abcdef" for c in hex_key):
        raise KnowError("bad key file")
    # Ensure restrictive permissions on POSIX
    if os.name == "posix":
        try:
            os.chmod(str(p), 0o600)
        except OSError:
            if p.stat().st_mode & 0o077:
                raise KnowError("key file is readable by others and its permissions can't be fixed")
    return bytes.fromhex(hex_key)


def payload_hash(cfg, text):
    """Return first 16 hex characters of HMAC-SHA256 of text, keyed per install.
    Returns None when text is None."""
    if text is None:
        return None
    key = _load_or_create_payload_key(cfg)
    h = hmac.new(key, text.encode("utf-8"), "sha256")
    return h.hexdigest()[:16]


def route(cfg, privacy_class, local_available):
    """Return (destinations, action) from the config's routing table.
    local_available: bool, whether a local model is configured and reachable.

    health and never always route to hold, regardless of config.
    unknown routes exactly like personal.
    A config value other than cloud/local/none raises KnowError."""
    # health and never are always held; the config can't change that
    if privacy_class in ("health", "never"):
        return ["hold"], "hold"

    # unknown routes exactly like personal
    lookup_class = privacy_class if privacy_class != "unknown" else "personal"

    routes_cfg = cfg.get("know", {}).get("routes", {})
    route_to = routes_cfg.get(lookup_class, ROUTE_DEFAULTS.get(lookup_class, "local"))

    if route_to not in _VALID_ROUTE_VALUES:
        raise KnowError("invalid route %r for class %r; must be cloud, local, or none" % (route_to, lookup_class))

    if route_to == "cloud":
        prov = cfg["models"].get("classifier_provider", "offline")
        model = cfg["models"].get("classifier_model", "")
        dest = "cloud:%s/%s" % (prov, model) if model else "cloud:%s" % prov
        return [dest], "send"
    elif route_to == "local":
        if local_available:
            model = cfg.get("chat_audit", {}).get("local_model", "") or "local"
            return ["local:%s" % model], "send"
        else:
            return ["hold"], "hold"
    else:  # none
        return ["hold"], "hold"


def card_markdown(card):
    """Return a short markdown block for a routing card: a table of non-empty fields."""
    id_str = card.get("id", "?")
    lines = ["### Routing Card %s" % id_str, "", "| Field | Value |", "|-------|-------|"]
    fields = [
        ("task", "Task"), ("project", "Project"), ("input", "Input"), ("size", "Size"),
        ("kind", "Kind"), ("privacy_class", "Privacy"), ("class_source", "Class source"),
        ("action", "Action"), ("owner", "Owner"), ("rung", "Rung"),
        ("confidence", "Confidence"), ("tokens_in", "Tokens in"), ("tokens_out", "Tokens out"),
        ("cost", "Cost"), ("build_card", "Build card"), ("note", "Note"),
        ("authority", "Authority"), ("purpose", "Purpose"), ("source", "Source"),
        ("verification", "Verification"),
    ]
    for key, label in fields:
        val = card.get(key)
        if val is not None and val != "" and val != [] and val != {}:
            if isinstance(val, float):
                val = "%.2f" % val
            lines.append("| %s | %s |" % (label, str(val)))
    # held, destinations, derived_from, payload_hash as special rows
    held = card.get("held")
    if held:
        lines.append("| Held | %s |" % ", ".join("%s: %d" % (k, v) for k, v in sorted(held.items())))
    dests = card.get("destinations")
    if dests:
        lines.append("| Destinations | %s |" % ", ".join(dests))
    df = card.get("derived_from")
    if df:
        lines.append("| Derived from | %s |" % ", ".join(df))
    ph = card.get("payload_hash")
    if ph:
        lines.append("| Payload hash | %s |" % ph)
    rd = card.get("route_decision")
    if rd:
        lines.append("| Route decision | %s |" % str(rd))
    return "\n".join(lines)


def day_line(records):
    """Return one summary line for a day's records."""
    rcs = [r for r in records if r.get("type") == "routing_card"]
    rxs = [r for r in records if r.get("type") == "receipt"]

    if not rcs and not rxs:
        return "nothing recorded"

    tasks = {r.get("task", "") for r in rcs if r.get("task")}
    parts = ["%d tasks" % len(tasks)]

    # per-class local/cloud/hold counts
    class_dest = {}
    for r in rcs:
        pc = r.get("privacy_class", "unknown")
        if pc not in class_dest:
            class_dest[pc] = {"local": 0, "cloud": 0, "hold": 0}
        for dest in r.get("destinations") or []:
            if dest.startswith("local:"):
                class_dest[pc]["local"] += 1
            elif dest.startswith("cloud:"):
                class_dest[pc]["cloud"] += 1
            elif dest == "hold":
                class_dest[pc]["hold"] += 1
        if r.get("action") == "hold" and not r.get("destinations"):
            class_dest[pc]["hold"] += 1

    for pc in sorted(class_dest):
        d = class_dest[pc]
        bits = []
        if d["local"]:
            bits.append("to local %d" % d["local"])
        if d["cloud"]:
            bits.append("to cloud %d" % d["cloud"])
        if d["hold"]:
            bits.append("held %d" % d["hold"])
        if bits:
            parts.append("%s %s" % (pc, ", ".join(bits)))

    # coverage gaps
    gaps = sum(1 for rx in rxs if rx.get("still_needed") or (rx.get("coverage") or {}).get("skipped"))
    if gaps:
        parts.append("%d coverage gap%s" % (gaps, "s" if gaps != 1 else ""))

    # unverified count
    unverified = sum(1 for r in rcs if r.get("verification") != "verified")
    unverified += sum(1 for rx in rxs if rx.get("verification") != "verified")
    if unverified:
        parts.append("%d unverified" % unverified)

    return " · ".join(parts) if parts else "nothing recorded"
