#!/usr/bin/env python3
"""Dated copy of your vault to a folder OUTSIDE the vault (config: backup.dest). Never deletes anything
unless you pass --prune, which removes only the oldest dated copies beyond backup.keep.
Use: backup.py [--prune] [--dry-run]
"""
import datetime
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("--prune", action="store_true", help="remove dated copies beyond backup.keep (oldest first)")
    args, cfg = cli.start(p, "backup", argv)
    v, dest = C.vault(cfg), pathlib.Path(C.expand(cfg["backup"]["dest"]))
    if not v.is_dir():
        print("vault not found:", v)
        return 2
    if cli.inside(dest, v):
        print("backup.dest must be outside the vault:", dest)
        return 2
    base = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")      # seconds, so two backups in a minute differ
    stamp, n_try = base, 1
    while (dest / stamp).exists():                                   # same second too: add a suffix, never fail or overwrite
        n_try += 1
        stamp = "%s-%d" % (base, n_try)
    target = dest / stamp / v.name
    n = sum(1 for _ in v.rglob("*") if _.is_file())
    print("backup: %d files, %s -> %s" % (n, v, target))
    if args.dry_run:
        print("[dry-run] nothing copied")
    else:
        shutil.copytree(v, target, ignore=shutil.ignore_patterns(".trash"))
        print("done")
    old = sorted(d for d in dest.glob("????-??-??_????*")) if dest.is_dir() else []
    extra = old[:-int(cfg["backup"]["keep"])] if len(old) > int(cfg["backup"]["keep"]) else []
    if extra:
        print("%d copies beyond keep=%s%s" % (len(extra), cfg["backup"]["keep"], "" if args.prune else " (use --prune to remove the oldest)"))
        if args.prune and not args.dry_run:
            for d in extra:
                shutil.rmtree(d)
                print("pruned", d.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
