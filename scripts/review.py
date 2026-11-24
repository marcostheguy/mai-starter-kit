#!/usr/bin/env python3
"""The one human gate: a short review page, then apply your answer.

  review.py page                         write Review/review page YYYY-MM-DD.md, print the numbered list
  review.py apply "ok 1 3; to 2 wiki; drop 4; ok rest" [--apply]
                                         act on your answer (a dry run unless --apply)
Words: ok N (use the proposed route) | to N <ledger|todoist|calendar|wiki> | drop N | rest (all not named).
Numbers: 1 4, 1,4, 1-3. Nothing is deleted: dropped captures move to Inbox/_dropped.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cards, cli, config as C  # noqa: E402

TOP_N = 15


def pending(cfg):
    return sorted((c for c in cards.load_cards(cfg).values() if c["status"] == "needs_review"),
                  key=lambda c: (-c["confidence"], c["id"]))


def map_path(cfg, day):
    return C.private_dir(cfg) / "review" / ("map-%s.json" % day)


def page(cfg, dry):
    day = cards.today(cfg).isoformat()
    todo = pending(cfg)
    mp0 = map_path(cfg, day)
    if mp0.exists():   # keep numbers stable within a day: an answer to an earlier list must hit the same cards
        old = [i for _, i in sorted(json.loads(mp0.read_text(encoding="utf-8")).items(), key=lambda kv: int(kv[0]))]
        byid = {c["id"]: c for c in todo}
        todo = [byid[i] for i in old if i in byid] + [c for c in todo if c["id"] not in old]
    todo = todo[:TOP_N]
    allc = cards.load_cards(cfg).values()
    routed = [c for c in allc if c["status"] == "routed" and c["day"] == day]
    lines = ["# Review %s" % day, "", "%d waiting · %d routed automatically today · answer in your Claude chat, e.g. `ok 1 3; to 2 wiki; drop 4; ok rest`" % (len(todo), len(routed)), ""]
    for i, c in enumerate(todo, 1):
        lines.append("%d. **%s** (%s, conf %.2f) %s: %s" % (i, c["route"], c["kind"], c["confidence"], c["id"], c["action"]))
    if routed:
        lines += ["", "Routed today (nothing to do, listed so you can see them):"] + ["- %s -> %s: %s" % (c["id"], c["route"], c["action"]) for c in routed]
    text = "\n".join(lines) + "\n"
    print(text)
    out = C.vault(cfg) / "Review" / ("review page %s.md" % day)
    cli.write_new(out, "---\norigin: ai\nstatus: draft\n---\n" + text, dry)
    if not dry:
        mp = map_path(cfg, day)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps({str(i): c["id"] for i, c in enumerate(todo, 1)}), encoding="utf-8")


def numbers(tok, size):
    out = []
    for part in re.split(r"[,\s]+", tok.strip()):
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            out += list(range(int(m[1]), int(m[2]) + 1))
        elif part.isdigit():
            out.append(int(part))
    return [n for n in out if 1 <= n <= size]


def parse(answer):
    """-> list of (verb, [numbers] or 'rest', dest)"""
    acts = []
    for clause in (c.strip() for c in answer.split(";") if c.strip()):
        m = re.match(r"(ok|keep|drop|to)\s+(.*)$", clause, re.I)
        if not m:
            raise ValueError("don't understand: %r" % clause)
        verb, rest = m[1].lower(), m[2].strip()
        dest = None
        if verb == "to":
            mm = re.match(r"(.+?)\s+(ledger|todoist|calendar|wiki)$", rest, re.I)
            if not mm:
                raise ValueError("'to' needs numbers then a place: %r" % clause)
            rest, dest = mm[1], mm[2].lower()
        acts.append((verb, "rest" if rest.lower() == "rest" else rest, dest))
    return acts


def apply(cfg, answer, do_it):
    day = cards.today(cfg).isoformat()
    mp = map_path(cfg, day)
    if not mp.exists():
        print("no review map for today: run `review.py page` first")
        return 1
    ids = json.loads(mp.read_text(encoding="utf-8"))
    allc = cards.load_cards(cfg)
    size, named, plan = len(ids), set(), []
    for verb, tok, dest in parse(answer):
        nums = None if tok == "rest" else numbers(tok, size)
        plan.append((verb, nums, dest))
        if nums:
            named.update(nums)
    for verb, nums, dest in plan:
        for n in (nums if nums is not None else [k for k in range(1, size + 1) if k not in named]):
            c = allc.get(ids[str(n)])
            if not c or c["status"] != "needs_review":
                continue
            new = dict(c)
            if verb == "drop":
                new.update(route="drop", status="dropped")
            else:
                if dest:
                    new["route"] = dest
                new["status"] = "kept" if new["route"] != "drop" else "dropped"
            print("%s: %s -> %s (%s)" % (c["id"], c["route"], new["route"], new["status"]))
            if do_it:
                cards.save_card(cfg, new)
                cards.deliver(cfg, new)
    if not do_it:
        print("(dry run: add --apply to act)")
    return 0


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("mode", choices=["page", "apply"])
    p.add_argument("answer", nargs="?", default="")
    p.add_argument("--apply", action="store_true", help="really do it (apply mode only)")
    args, cfg = cli.start(p, "review", argv)
    if args.mode == "page":
        page(cfg, args.dry_run)
        return 0
    if not args.answer:
        p.error("apply needs an answer string")
    try:
        return apply(cfg, args.answer, args.apply and not args.dry_run)
    except ValueError as e:
        print("could not read your answer:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
