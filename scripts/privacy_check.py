#!/usr/bin/env python3
"""Check text for private content before it leaves your machine (the privacy gate, from the command line).
Reads a file, or stdin with '-'. Prints categories and counts, never the matched words.
Exit 0 = clean (or log mode), 1 = would be blocked. Any script can also call kitlib.privacy.gate().
Use: privacy_check.py FILE|- [--mode block|log] [--dry-run]
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, privacy  # noqa: E402


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("file", nargs="?", default="-")
    p.add_argument("--mode", choices=("block", "log"), help="override config privacy.mode for this check")
    args, cfg = cli.start(p, None, argv)
    if args.mode:
        cfg["privacy"] = dict(privacy.settings(cfg), mode=args.mode)
    if args.dry_run and args.file == "-":
        print("[dry-run] would read stdin and scan it")
        return 0
    text = sys.stdin.read() if args.file == "-" else pathlib.Path(args.file).read_text(encoding="utf-8", errors="replace")
    findings = privacy.scan(cfg, text)
    for f in findings:
        print("%-11s %-34s x%d" % (f["category"], f["label"], f["count"]))
    if not findings:
        print("clean: nothing found")
        return 0
    blocked = any(f["category"] == "never_send" for f in findings) or privacy.settings(cfg)["mode"] == "block"
    print("would be %s (mode %s)" % ("BLOCKED" if blocked else "logged and allowed", privacy.settings(cfg)["mode"]))
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
