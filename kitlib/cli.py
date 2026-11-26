"""Common command line and safe-write helpers: every script has --help, --dry-run, --config."""
import argparse
import pathlib
import re
import sys

from . import config as C


def parser(desc):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--dry-run", action="store_true", help="show what would happen; write nothing, call no network")
    p.add_argument("--config", help="path to config.toml (default: the kit's own config.toml)")
    return p


def start(p, module=None, argv=None):
    """Parse args, load config. Returns (args, cfg). Exits 2 with a clear line on a config problem."""
    args = p.parse_args(argv)
    try:
        cfg = C.load(args.config)
    except C.ConfigError as e:
        print("config problem:", e, file=sys.stderr)
        sys.exit(2)
    try:                                  # the build log runs on every kit script, whatever else happens (not on --dry-run: that writes nothing)
        from . import buildlog
        if not args.dry_run:
            buildlog.check(cfg)
    except Exception:
        pass
    if not args.dry_run:
        try:
            from . import stamps
            stamps.write(cfg, pathlib.Path(sys._getframe(1).f_globals.get("__file__") or sys.argv[0]).stem)
        except Exception:
            pass
    if module and not C.module_on(cfg, module) and not args.dry_run:
        print("module '%s' is off in %s. Turn it on there to run it." % (module, cfg["_path"]))
        sys.exit(0)
    return args, cfg


def inside(path, root):
    try:
        pathlib.Path(path).resolve().relative_to(pathlib.Path(root).resolve())
        return True
    except ValueError:
        return False


def write_new(path, text, dry=False):
    """Create a file; never overwrite an existing one (adds ' (2)', ' (3)')."""
    path = pathlib.Path(path)
    n, base = 1, path
    while path.exists():
        n += 1
        path = base.with_name("%s (%d)%s" % (base.stem, n, base.suffix))
    if dry:
        print("[dry-run] would create", path)
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def append_under(path, heading, text, dry=False):
    """Add text at the end of the '## <heading>' section (e.g. Open), so it never lands under a later 'Done'.
    No such heading: append at the end. Keeps the file's own line endings (CRLF stays CRLF)."""
    path = pathlib.Path(path)
    if dry or not path.exists():
        return append(path, text, dry)
    with open(path, encoding="utf-8", newline="") as f:
        raw = f.read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    start = next((i for i, ln in enumerate(lines) if re.match(r"#{1,6}\s*%s\s*$" % re.escape(heading), ln.strip(), re.I)), None)
    if start is None:
        return append(path, text, dry)
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"#{1,6}\s", lines[i])), len(lines))
    while end > start + 1 and not lines[end - 1].strip():   # after the section's last row, before its blank lines
        end -= 1
    lines[end:end] = [x for x in text.replace("\r\n", "\n").split("\n") if x != ""]
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(nl.join(lines))


def append(path, text, dry=False):
    path = pathlib.Path(path)
    if dry:
        print("[dry-run] would append to %s: %s" % (path, text.strip()[:80]))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
