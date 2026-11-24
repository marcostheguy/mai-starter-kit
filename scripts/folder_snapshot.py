#!/usr/bin/env python3
"""Local git history for chosen folders (scripts, a research folder). Copies small text/code files only
into a repo folder, commits when something changed, NEVER pushes. Config: [snapshot] sources, repo.
Use: folder_snapshot.py [--dry-run]
"""
import pathlib
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402

KEEP = {".py", ".sh", ".ps1", ".md", ".txt", ".toml", ".json", ".yaml", ".yml", ".js", ".html", ".css"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".obsidian"}
MAX = 300_000


def files(src):
    for f in src.rglob("*"):
        if f.is_file() and f.suffix.lower() in KEEP and f.stat().st_size <= MAX and not (set(f.parts) & SKIP_DIRS):
            yield f


def dest_names(srcs):
    """One destination folder per source, unique even when two sources share a name (scripts, scripts-2)."""
    used, out = {}, []
    for s in srcs:
        base, n, name = s.name or "root", 1, s.name or "root"
        while name in used and used[name] != s:
            n += 1
            name = "%s-%d" % (base, n)
        used[name] = s
        out.append(name)
    return out


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    args, cfg = cli.start(p, "snapshot", argv)
    srcs = [pathlib.Path(C.expand(s)) for s in cfg["snapshot"]["sources"]]
    repo = pathlib.Path(C.expand(cfg["snapshot"]["repo"]))
    if not srcs:
        print("no folders listed in [snapshot] sources")
        return 0
    if not shutil.which("git") and not args.dry_run:
        print("git is not installed")
        return 2
    total = 0
    names = dest_names(srcs)
    for s, dname in zip(srcs, names):
        if not s.is_dir():
            print("skip (not a folder):", s)
            continue
        fl = list(files(s))
        total += len(fl)
        print("%s: %d files" % (s, len(fl)))
        if args.dry_run:
            continue
        for f in fl:
            t = repo / dname / f.relative_to(s)
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, t)
    if args.dry_run:
        print("[dry-run] would commit %d files into %s" % (total, repo))
        return 0
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo).returncode == 0:
        print("no changes")
        return 0
    subprocess.run(["git", "-c", "user.name=kit", "-c", "user.email=kit@localhost", "commit", "-q", "-m", "snapshot"], cwd=repo, check=True)
    print("committed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
