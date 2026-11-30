#!/usr/bin/env python3
"""Inbox -> card -> route. The first half of the Inbox-to-Shipped spine.

Every file in your Inbox folder becomes one card: what it is, where it should go
(ledger | todoist | calendar | wiki | drop), the next action, and a confidence score.
  - confidence >= the threshold in config: the route is written to a local file
    (LEDGER.md or Routed/*.md) and the capture moves to Inbox/_processed.
  - below it, or when the route is "drop": the card waits for you in the review page.
Nothing is sent anywhere. Todoist and Calendar routes are queue files your Claude chat acts on after your yes.
The classifier is set in config.toml: offline (rules, no network), openrouter, or anthropic.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cards, cli, config as C, llm  # noqa: E402

SYSTEM = ("You sort one captured note for a personal knowledge system. Reply with JSON only: "
          '{"kind": task|event|idea|reference|note, "route": ledger|todoist|calendar|wiki|drop, '
          '"action": "<one-line next action>", "owner": me|assistant|other, "confidence": 0..1}. '
          "ledger = something to do someday; todoist = a task with a date; calendar = a time-bound event; "
          "wiki = something to learn or file; drop = noise. Be honest about low confidence.")


def classify(cfg, text, dry, input_name=""):
    m = cfg["models"]
    never = [t.lower() for t in m.get("never_send_terms", []) if t]
    if m["classifier_provider"] == "offline" or dry or any(t in text.lower() for t in never):
        r = cards.offline_classify(text)
        if any(t in text.lower() for t in never):
            r["confidence"] = 0.0          # a private term: stays local, a person decides
        return cards.normalise(r), "offline"
    try:
        return cards.normalise(llm.extract_json(llm.chat(cfg, SYSTEM, text[:4000], task="inbox", input_name=input_name, kind="note", purpose="classify"))), m["classifier_provider"]
    except (llm.LLMError, ValueError) as e:
        print("  classifier failed (%s): falling back to rules, flagged for review" % e)
        r = cards.offline_classify(text)
        r["confidence"] = 0.0
        return cards.normalise(r), "offline"


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "router", argv)
    inbox = C.inbox(cfg)
    if not inbox.is_dir():
        print("no inbox folder at", inbox)
        return 0
    known = cards.load_cards(cfg)
    day = cards.today(cfg)
    thr = float(cfg["models"]["escalation_threshold"])
    n_routed = n_review = 0
    for f in sorted(inbox.iterdir()):
        if not f.is_file() or f.name.startswith(("_", ".")) or f.suffix.lower() not in (".md", ".txt"):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        cid = cards.make_id(day, f.name + text)
        if cid in known:
            continue
        r, by = classify(cfg, text, args.dry_run, input_name=f.name)
        card = dict(r, id=cid, day=day.isoformat(), source=str(f), classifier=by)
        auto = r["confidence"] >= thr and r["route"] != "drop"
        card["status"] = "routed" if auto else "needs_review"
        print("%s  %-8s %-8s conf %.2f  %s  %s" % (cid, r["kind"], r["route"], r["confidence"], card["status"], f.name))
        cards.save_card(cfg, card, args.dry_run)
        if auto:
            cards.deliver(cfg, card, args.dry_run)
            n_routed += 1
        else:
            n_review += 1
    print("done: %d routed, %d waiting for review%s" % (n_routed, n_review, " (dry run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
