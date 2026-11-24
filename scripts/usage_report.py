#!/usr/bin/env python3
"""Totals from your model usage log (private_dir/usage/log.jsonl): calls, tokens and cost by day, provider and model.
The log holds no prompt or reply text, so this report is safe to share (contribute.py includes it).
Use: usage_report.py [--days N]
"""
import collections
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, llm  # noqa: E402


def read(cfg, days=None):
    p = llm.usage_path(cfg)
    rows = []
    if not p.exists():
        return rows
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat() if days else ""
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and str(r.get("time", ""))[:10] >= cutoff:
            rows.append(r)
    return rows


def _add(tot, r):
    tot["calls"] += 1
    tot["failed"] += 0 if r.get("ok", True) else 1
    for k in ("tokens_in", "tokens_out"):
        v = r.get(k)
        tot[k] += v if isinstance(v, (int, float)) else 0
    c = r.get("cost")
    if isinstance(c, (int, float)):
        tot["cost"] += c
        tot["cost_known"] += 1


def summarize(rows):
    """Counts and totals only, grouped by day, provider, model, tier and purpose."""
    out = {"total": None}
    fresh = lambda: {"calls": 0, "failed": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0, "cost_known": 0}  # noqa: E731
    out["total"] = fresh()
    for key in ("day", "provider", "model", "tier", "purpose"):
        out[key] = collections.defaultdict(fresh)
    for r in rows:
        _add(out["total"], r)
        _add(out["day"][str(r.get("time", ""))[:10] or "?"], r)
        for key in ("provider", "model", "tier", "purpose"):
            _add(out[key][str(r.get(key) or "?")], r)
    return out


def _line(name, t):
    cost = ("$%.4f" % t["cost"]) if t["cost_known"] else "cost not reported"
    fail = (", %d failed" % t["failed"]) if t["failed"] else ""
    return "- %s: %d calls%s, %d tokens in, %d out, %s" % (name, t["calls"], fail, t["tokens_in"], t["tokens_out"], cost)


def render(rows):
    if not rows:
        return "No model calls logged yet."
    s, lines = summarize(rows), []
    lines.append(_line("all", s["total"]))
    for key, title in (("day", "By day"), ("provider", "By provider"), ("model", "By model"), ("tier", "By tier"), ("purpose", "By purpose")):
        lines += ["", title]
        lines += [_line(k, v) for k, v in sorted(s[key].items())]
    return "\n".join(lines)


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("--days", type=int, help="only the last N days")
    args, cfg = cli.start(p, None, argv)
    print(render(read(cfg, args.days)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
