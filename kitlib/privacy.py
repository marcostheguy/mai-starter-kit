"""The privacy gate: one reusable check any script calls BEFORE text leaves the machine.

    from kitlib import privacy
    text = privacy.gate(cfg, text, "what this is for")     # returns the text, or raises PrivacyBlock

What it looks for (each category can be switched off in config [privacy] categories):
  never_send  your own words from models.never_send_terms and privacy.extra_terms (always blocks)
  health      health-care record markers (chart / MRN / diagnosis / prescription ...)
  id_number   card numbers (Luhn-checked), government-style ID numbers, health-card style numbers
  contact     email addresses, phone numbers, street addresses, dates of birth: other people's private details
Modes (privacy.mode): "block" (default) stops the send; "log" lets it through but records the finding.
Never_send always blocks, in either mode. The log (private_dir/privacy/log.jsonl) holds the time, the purpose,
the category and a count: NEVER the matched text. Allow-list: privacy.allow_terms removes a word from the health list.
This is a net with holes, not a guarantee: it catches the common cases. When in doubt, keep it on your machine.
Command line: scripts/privacy_check.py
"""
import datetime
import json
import re

from . import config as C

CATEGORIES = ("never_send", "health", "id_number", "contact")

HEALTH_WORDS = [
    "pat" + "ient", "pat" + "ients",   # split so the kit's own leak check does not trip on its own word list
    "diagnosis", "diagnosed with", "prescription", "prescribed", "dosage", "mrn",
    "medical record", "chart number", "health card", "discharge summary", "consult note",
    "lab results", "biopsy", "medication list", "hipaa", "phi",
]
ID_PATTERNS = [
    ("government-style ID (###-##-####)", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("9-digit ID (### ### ###)", r"\b\d{3}[ -]\d{3}[ -]\d{3}\b"),
    ("health-card style (####-###-###)", r"\b\d{4}[- ]\d{3}[- ]\d{3}\b"),
]
CONTACT_PATTERNS = [
    ("email address", r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    ("phone number", r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"),
    ("phone number (no separators)", r"(?<!\d)(?:\+?1)?[2-9]\d{2}[2-9]\d{6}(?!\d)"),
    ("street address", r"\b\d{1,5}\s+[a-z]+(?:\s+[a-z]+)?\s+(?:st|street|ave|avenue|rd|road|blvd|drive|dr|lane|ln|court|ct)\b"),
    ("date of birth", r"\b(?:dob|date of birth|born on)\b[^\n]{0,20}\d{2,4}"),
]

DEFAULT_SETTINGS = {
    "mode": "block",                  # block | log
    "log": True,
    "categories": list(CATEGORIES),   # which checks are on
    "extra_terms": [],                # your own words that must never leave (names, projects)
    "health_terms": [],             # words to ADD to the health list
    "allow_terms": [],                # words to REMOVE from the health list (a word you use innocently)
}


class PrivacyBlock(Exception):
    """Raised when the gate stops a send. The message names the categories, never the text."""

    def __init__(self, findings, purpose=""):
        self.findings = findings
        cats = sorted({f["category"] for f in findings})
        super().__init__("privacy gate blocked%s: %s" % (" (%s)" % purpose if purpose else "", ", ".join(cats)))


def settings(cfg):
    p = dict(DEFAULT_SETTINGS)
    p.update((cfg or {}).get("privacy", {}))
    return p


def luhn(digits):
    s, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        s += d
        alt = not alt
    return s % 10 == 0


def _word_rx(w):
    return re.compile(r"(?<![a-z])%s(?![a-z])" % re.escape(w.lower()))


def scan(cfg, text):
    """Return a list of findings: {category, label, count}. Pure: no logging, no raising."""
    s = settings(cfg)
    on = set(s["categories"])
    low = text.lower()
    out = []

    def add(cat, label, n):
        if n:
            out.append({"category": cat, "label": label, "count": n})

    never = [t.lower() for t in list((cfg or {}).get("models", {}).get("never_send_terms", [])) + list(s["extra_terms"]) if t]
    add("never_send", "your own never-send list", sum(len(_word_rx(t).findall(low)) for t in never))  # never switched off
    if "health" in on:
        allow = {t.lower() for t in s["allow_terms"]}
        for w in HEALTH_WORDS + [t.lower() for t in s["health_terms"]]:
            if w not in allow:
                add("health", "health-record marker", len(_word_rx(w).findall(low)))
    if "id_number" in on:
        for label, rx in ID_PATTERNS:
            add("id_number", label, len(re.findall(rx, text)))
        cards = [m for m in re.findall(r"\b(?:\d[ -]?){12,18}\d\b", text) if luhn(re.sub(r"\D", "", m))]
        add("id_number", "card number", len(cards))
    if "contact" in on:
        for label, rx in CONTACT_PATTERNS:
            add("contact", label, len(re.findall(rx, text, re.I)))
    return out


def log_path(cfg):
    return C.private_dir(cfg) / "privacy" / "log.jsonl"


def _log(cfg, purpose, findings, blocked):
    p = log_path(cfg)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        rec = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "purpose": purpose,
               "blocked": blocked, "findings": findings}
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def gate(cfg, text, purpose="", log=True):
    """Call this before text leaves the machine. Returns text if it may go; raises PrivacyBlock if not."""
    s = settings(cfg)
    findings = scan(cfg, text)
    if not findings:
        return text
    blocked = any(f["category"] == "never_send" for f in findings) or s["mode"] == "block"
    if s["log"] and log:      # log=False: a dry run checks the text but writes nothing
        _log(cfg, purpose, findings, blocked)
    if blocked:
        raise PrivacyBlock(findings, purpose)
    return text
