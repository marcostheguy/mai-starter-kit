"""A list of fingerprints (hashes) of every shipped file, so the kit can say which files YOU changed, by name only.
tools/make_manifest.py writes kit-manifest.json at release. Line endings are normalised so Windows copies compare equal."""
import hashlib
import json
import os
import pathlib

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "contributions", "private", ".pytest_cache"}
SKIP_FILES = {".git", "config.toml", "answers.json", "kit-manifest.json", ".DS_Store"}
MANIFEST = "kit-manifest.json"
BLANKS = ("{{NAME}}", "{{TIMEZONE}}", "{{AREAS_LIST}}", "{{AREAS_TABLE}}", "{{GOALS_LIST}}")   # setup.py fills these, so those files cannot be compared


def fingerprint(path):
    data = pathlib.Path(path).read_bytes()
    if b"\0" not in data[:4096]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def scan(root):
    root, out = pathlib.Path(root), {}
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for name in sorted(fn):
            p = pathlib.Path(dp) / name
            if name in SKIP_FILES or name.endswith((".bak", ".pyc")) or p.is_symlink():
                continue
            out[p.relative_to(root).as_posix()] = fingerprint(p)
    return out


def write(root):
    root = pathlib.Path(root)
    (root / MANIFEST).write_text(json.dumps(scan(root), indent=1, sort_keys=True) + "\n", encoding="utf-8")


def compare(root):
    """Returns (changed, added, removed) file names against the shipped list. All three empty if no list exists."""
    root = pathlib.Path(root)
    try:
        shipped = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    now = scan(root)
    return (sorted(k for k in now if k in shipped and now[k] != shipped[k]),
            sorted(k for k in now if k not in shipped), sorted(k for k in shipped if k not in now))


def vault_changes(vault, root):
    """Files in your vault's Prompts/ and Templates/ that differ from the kit's template, or that you added."""
    vault, tpl, changed, added = pathlib.Path(vault), pathlib.Path(root) / "vault-template", [], []
    for d in ("Prompts", "Templates"):
        if not (vault / d).is_dir():
            continue
        for p in sorted((vault / d).rglob("*")):
            if not p.is_file() or p.name == ".DS_Store":
                continue
            rel = p.relative_to(vault).as_posix()
            src = tpl / rel
            if not src.exists():
                added.append(rel)
            elif fingerprint(p) != fingerprint(src) and not any(b in src.read_text(encoding="utf-8", errors="ignore") for b in BLANKS):
                changed.append(rel)
    return changed, added
