#!/usr/bin/env python3
"""Which models on OpenRouter are free right now? Reads the public model list (no key), writes a report to
private_dir/models/ and says which are new since the last run. It switches nothing on: you pick.
Use: models_refresh.py [--dry-run]
"""
import datetime
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "models_refresh", argv)
    d = C.private_dir(cfg) / "models"
    print("reads https://openrouter.ai/api/v1/models (public list), writes to", d)
    if args.dry_run:
        print("[dry-run] no network call")
        return 0
    data = json.load(urllib.request.urlopen(urllib.request.Request("https://openrouter.ai/api/v1/models", headers={"User-Agent": "mai-starter-kit"}), timeout=30))
    free = sorted(m["id"] for m in data.get("data", []) if str(m.get("pricing", {}).get("prompt")) == "0" and str(m.get("pricing", {}).get("completion")) == "0")
    d.mkdir(parents=True, exist_ok=True)
    state = d / "last_free.json"
    old = set(json.loads(state.read_text())) if state.exists() else set()
    new = [m for m in free if m not in old]
    (d / ("free models %s.md" % datetime.date.today().isoformat())).write_text(
        "# Free models %s\n\n%d free. New since last run: %d\n\n" % (datetime.date.today(), len(free), len(new)) + "\n".join("- %s%s" % (m, " (new)" if m in new else "") for m in free) + "\n", encoding="utf-8")
    state.write_text(json.dumps(free))
    print("%d free models, %d new" % (len(free), len(new)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
