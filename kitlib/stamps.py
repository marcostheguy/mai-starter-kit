"""One tiny file per script, <private_dir>/stamps/<script>.txt, holding the time it last ran. scripts/schedules.py reads them
to show what ran and what is late. Written by cli.start(); never raises; holds a time and nothing else."""
import datetime
import pathlib
import sys

from . import config as C


def stamp_dir(cfg):
    return C.private_dir(cfg) / "stamps"


def write(cfg, name=None):
    try:
        name = name or pathlib.Path(sys.argv[0]).stem
        d = stamp_dir(cfg)
        d.mkdir(parents=True, exist_ok=True)
        (d / (name + ".txt")).write_text(datetime.datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
    except Exception:
        pass


def read(cfg, name):
    try:
        return datetime.datetime.fromisoformat((stamp_dir(cfg) / (name + ".txt")).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
