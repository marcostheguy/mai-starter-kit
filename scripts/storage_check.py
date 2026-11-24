#!/usr/bin/env python3
"""Read-only health check of your vault: size, ten biggest files, broken [[wikilinks]], free disk space.
Use: storage_check.py [--dry-run]   (it only reads, so --dry-run changes nothing)
"""
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C, links  # noqa: E402


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "storage_check", argv)
    v = C.vault(cfg)
    if not v.is_dir():
        print("vault not found:", v)
        return 2
    fl = [f for f in v.rglob("*") if f.is_file()]
    print("%d files, %.1f MB" % (len(fl), sum(f.stat().st_size for f in fl) / 1e6))
    for f in sorted(fl, key=lambda f: -f.stat().st_size)[:10]:
        print("  %7.1f KB  %s" % (f.stat().st_size / 1e3, f.relative_to(v)))
    b = links.check(v)
    print("broken wikilinks: %d" % len(b))
    for page, tgt in b[:20]:
        print("  %s -> [[%s]]" % (page, tgt))
    print("free disk: %.1f GB" % (shutil.disk_usage(v).free / 1e9))
    return 0


if __name__ == "__main__":
    sys.exit(main())
