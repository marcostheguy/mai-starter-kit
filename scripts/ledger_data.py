#!/usr/bin/env python3
"""Turn your ledger page(s) into one data.json for dashboards and your assistant.
A ledger row is a markdown list line: `- text #tag due:2026-12-01 p1`. Done rows start with `- [x]` or sit under a 'Done' heading.
Config: [ledger] pages (relative to the vault), data_out.
Use: ledger_data.py [--dry-run]
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402


def parse(text, page):
    rows, done_section = [], False
    for line in text.splitlines():
        if re.match(r"#+\s*done", line, re.I):
            done_section = True
            continue
        m = re.match(r"\s*[-*]\s+(\[[ xX]\]\s+)?(.*\S)", line)
        if not m:
            continue
        t = m.group(2)
        due = re.search(r"due:(\d{4}-\d{2}-\d{2})", t)
        pr = re.search(r"\bp([1-4])\b", t)
        rows.append({"page": page, "text": t, "tags": re.findall(r"#([\w-]+)", t), "due": due.group(1) if due else None,
                     "priority": int(pr.group(1)) if pr else None,
                     "done": done_section or bool(m.group(1) and m.group(1).strip().lower() == "[x]")})
    return rows


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "ledger_data", argv)
    v, rows = C.vault(cfg), []
    for page in cfg["ledger"]["pages"]:
        f = v / page
        if f.exists():
            rows += parse(f.read_text(encoding="utf-8"), page)
        else:
            print("missing ledger page:", f)
    out = pathlib.Path(C.expand(cfg["ledger"]["data_out"]))
    print("%d rows (%d open) -> %s" % (len(rows), sum(not r["done"] for r in rows), out))
    if not args.dry_run:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
