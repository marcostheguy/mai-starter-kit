#!/usr/bin/env python3
"""Keep your Claude Code chats past the 30-day clean-up. Copies every transcript (.jsonl) into
private_dir/chat_copy/raw (never pruned) and writes a readable markdown copy of the turns.
Stays on your machine; nothing is uploaded. The transcript format is Claude Code's own and may change: check
the readable copies once after an app update.
Use: chat_copy.py [--dry-run]
"""
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402


def turns(path):
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        role = o.get("type")
        if role not in ("user", "assistant"):
            continue
        c = (o.get("message") or {}).get("content")
        if isinstance(c, list):
            c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
        if isinstance(c, str) and c.strip():
            yield role, c.strip()


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "chat_copy", argv)
    src = pathlib.Path(C.expand(cfg["chat_copy"]["claude_projects_dir"]))
    base = C.private_dir(cfg) / "chat_copy"
    if not src.is_dir():
        print("no Claude Code folder at", src)
        return 0
    new = 0
    for f in sorted(src.rglob("*.jsonl")):
        rel = f.relative_to(src)
        raw = base / "raw" / rel
        if raw.exists() and raw.stat().st_size == f.stat().st_size and int(raw.stat().st_mtime) == int(f.stat().st_mtime):
            continue
        new += 1
        print("copy", rel)
        if args.dry_run:
            continue
        raw.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, raw)
        md = base / "readable" / rel.with_suffix(".md")
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text("\n\n".join("**%s**\n%s" % (r.capitalize(), t) for r, t in turns(f)) + "\n", encoding="utf-8")
    print("%d new or changed transcripts%s" % (new, " (dry run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
