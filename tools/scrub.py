#!/usr/bin/env python3
"""Leak check. Scans every text file in the kit for private terms kept OUTSIDE the repo
(default ~/.mai-kit-scrub.txt, one term per line, case-insensitive, '#' comments).
Exit 0 only with zero hits. Exit 1 on any hit. Exit 2 if the term list is missing (fails closed).
Use: scrub.py [--terms FILE] [--root DIR] [--dry-run]    (--dry-run only lists what it would scan)
"""
import argparse
import os
import pathlib
import sys

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}
ROOT = pathlib.Path(__file__).resolve().parent.parent
# The kit's own public address is allowed to appear (the install step needs it). Nothing else is.
ALLOWED = ["github.com/marcostheguy/mai-starter-kit"]


def load_terms(path):
    out = []
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(s.lower())
    return out


def scan(root, terms):
    hits, scanned = [], 0
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for name in fn:
            if name == ".git":      # a git worktree's pointer file
                continue
            p = pathlib.Path(dp) / name
            rel = str(p.relative_to(root))
            if p.is_symlink():
                continue
            low_name = rel.lower()
            for t in terms:                       # file and folder NAMES too
                if t in low_name:
                    hits.append((rel, 0, t))
            try:
                data = p.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:4096]:
                continue                          # binary: skip
            scanned += 1
            for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                low = line.lower()
                for ok in ALLOWED:
                    low = low.replace(ok, "")
                for t in terms:
                    if t in low:
                        hits.append((rel, i, t))
    return hits, scanned


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--terms", default=os.path.expanduser("~/.mai-kit-scrub.txt"))
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--dry-run", action="store_true", help="list the files that would be scanned and stop")
    a = ap.parse_args(argv)
    if not os.path.exists(a.terms):
        print("scrub: term list not found: %s (fails closed)" % a.terms)
        return 2
    terms = load_terms(a.terms)
    if not terms:
        print("scrub: the term list is empty (fails closed)")
        return 2
    if a.dry_run:
        n = sum(len([f for f in fs]) for _, ds, fs in os.walk(a.root) if not (set(pathlib.Path(_).parts) & SKIP_DIRS))
        print("[dry-run] would scan about %d files against %d terms" % (n, len(terms)))
        return 0
    hits, scanned = scan(a.root, terms)
    for rel, line, t in hits:
        print("HIT %s:%s  term #%d" % (rel, line or "name", terms.index(t) + 1))
    print("scrub: %d files scanned, %d terms, %d hits" % (scanned, len(terms), len(hits)))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
