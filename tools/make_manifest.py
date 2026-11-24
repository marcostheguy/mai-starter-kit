#!/usr/bin/env python3
"""Write kit-manifest.json: a fingerprint of every shipped file. Run it once at release, after the last edit.
contribute.py compares your copy against it to list the files you changed (names only, never contents).
Use: make_manifest.py [--check]    --check exits 1 if the list is out of date (cleanroom_test uses it)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kitlib import manifest  # noqa: E402

if __name__ == "__main__":
    if "--check" in sys.argv:
        r = manifest.compare(ROOT)
        bad = r is None or any(r)
        print("kit-manifest.json is %s" % ("OUT OF DATE or missing: " + str(r) if bad else "current"))
        sys.exit(1 if bad else 0)
    manifest.write(ROOT)
    print("wrote", ROOT / manifest.MANIFEST)
