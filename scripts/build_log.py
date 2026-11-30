#!/usr/bin/env python3
"""Your running build log: what you changed in and around the kit, by name (never contents). It also runs by itself on every kit script run.
Use: build_log.py            check now and print the latest entries
     build_log.py why "..."  add a one-line reason for what you just changed
     build_log.py show [--days N]
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import buildlog, cli  # noqa: E402


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("action", nargs="?", default="check", choices=["check", "why", "show"])
    p.add_argument("text", nargs="*", help="the reason, for 'why'")
    p.add_argument("--days", type=int)
    p.add_argument("--project", default="none", help="project name for the build card")
    p.add_argument("--files", help="comma-separated list of files changed")
    p.add_argument("--tests", help="test results or count")
    p.add_argument("--review", help="review notes")
    p.add_argument("--minutes-saved", type=int, help="minutes saved by this step")
    args, cfg = cli.start(p, None, argv)
    if args.action == "why":
        if not args.text:
            print('give one line: build_log.py why "what and why"')
            return 2
        if args.dry_run:
            print("[dry-run] would add a why line")
            return 0
        file_list = [f.strip() for f in args.files.split(",")] if args.files else None
        bc_id = buildlog.why(cfg, " ".join(args.text), project=args.project,
                             files=file_list, tests=args.tests, review=args.review,
                             minutes_saved=args.minutes_saved)
        if bc_id:
            print("added %s" % bc_id)
        else:
            print("added the why line; no build card was written (see the know folder)")
        return 0
    if args.action == "check":
        print("checked (the check also runs on every kit script)" if not args.dry_run else "[dry-run] no check, nothing written")
    print(buildlog.render(buildlog.read(cfg, args.days or 14), share_all=True))
    print("\nlog: %s" % (buildlog.log_dir(cfg) / "build log.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
