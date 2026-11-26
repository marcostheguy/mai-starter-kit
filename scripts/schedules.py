#!/usr/bin/env python3
"""Everything in the kit that can run on a schedule, when it last ran, and whether it is late. Nothing here schedules anything:
`status` only reads (the time stamps scripts leave in <private_dir>/stamps, plus the files they write); `hint NAME` prints the exact
Mac, Windows and Claude-routine setup for one piece (TUTORIAL 3c walks through them one at a time).
Use: schedules.py status | schedules.py hint NAME | schedules.py list
"""
import datetime
from xml.sax.saxutils import escape as xml_escape
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C, stamps  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
H = 3600
# name: (module switch or None, script, args, when text, hour, minute, weekday or None (0=Mon), late after hours, what it does)
SCHEDULES = {
    "morning": (None, "day_packet.py", "morning", "daily 07:00", 7, 0, None, 26, "gathers your day into one small file for the morning prompt"),
    "night": (None, "day_packet.py", "night", "daily 21:30", 21, 30, None, 26, "gathers the day for the night prompt"),
    "sunday": (None, "day_packet.py", "sunday", "Sundays 09:00", 9, 0, 6, 8 * 24, "gathers the week for the Sunday reset"),
    "chat_copy": ("chat_copy", "chat_copy.py", "", "daily 22:00", 22, 0, None, 26, "keeps your Claude chats past the 30-day clean-up"),
    "chat_audit": (None, "chat_audit.py", "", "Sundays 22:15", 22, 15, 6, 8 * 24, "counts your chats and asks, so dropped asks show up"),
    "usage_report": (None, "usage_report.py", "--days 7", "Sundays 09:30", 9, 30, 6, 8 * 24, "totals what your model calls cost this week"),
    "delta_pull": ("delta_pull", "delta_pull.py", "", "daily 06:30", 6, 30, None, 26, "pulls new public research on your topics"),
    "backup": ("backup", "backup.py", "--prune", "daily 23:00", 23, 0, None, 26, "copies your vault to a dated backup folder"),
    "storage_check": ("storage_check", "storage_check.py", "", "Sundays 08:00", 8, 0, 6, 8 * 24, "checks disk space and broken links"),
    "models_refresh": ("models_refresh", "models_refresh.py", "", "Mondays 07:00", 7, 0, 0, 8 * 24, "lists the free models that are available"),
}
PACKET = {"morning", "night", "sunday"}


def _latest_file(paths):
    best = None
    for p in paths:
        try:
            t = datetime.datetime.fromtimestamp(p.stat().st_mtime)
        except OSError:
            continue
        best = t if best is None or t > best else best
    return best


def last_run(cfg, name):
    """Latest of the script's time stamp and the file it writes."""
    priv, found = C.private_dir(cfg), []
    s = SCHEDULES[name]
    if name in PACKET:
        found.append(_latest_file((priv / "packets").glob("* %s.md" % name) if (priv / "packets").is_dir() else []))
    else:
        found.append(stamps.read(cfg, s[1][:-3]))
    if name == "chat_audit":
        found.append(_latest_file([priv / "chat_audit" / "counts.json"]))
    elif name == "delta_pull":
        d = pathlib.Path(C.expand(cfg["delta"]["out_dir"]))
        found.append(_latest_file(d.glob("delta *.csv") if d.is_dir() else []))
    elif name == "backup":
        d = pathlib.Path(C.expand(cfg["backup"]["dest"]))
        found.append(_latest_file(d.glob("????-??-??_????*") if d.is_dir() else []))
    elif name == "models_refresh":
        found.append(_latest_file((priv / "models").glob("free models *.md") if (priv / "models").is_dir() else []))
    found = [f for f in found if f]
    return max(found) if found else None


def status(cfg, now=None):
    """Rows (name, state, last, text). state: ok | LATE | never | off."""
    now = now or datetime.datetime.now()
    rows = []
    for name, s in SCHEDULES.items():
        if s[0] and not C.module_on(cfg, s[0]):
            rows.append((name, "off", None, "switched off in config.toml (modules.%s)" % s[0]))
            continue
        last = last_run(cfg, name)
        if last is None:
            rows.append((name, "never", None, "has not run yet; scheduled: " + s[3]))
        elif (now - last).total_seconds() > s[7] * H:
            rows.append((name, "LATE", last, "last ran %s; expected %s" % (last.strftime("%Y-%m-%d %H:%M"), s[3])))
        else:
            rows.append((name, "ok", last, "last ran %s" % last.strftime("%Y-%m-%d %H:%M")))
    return rows


def hint(cfg, name):
    s = SCHEDULES[name]
    cmd_args = (s[1] + (" " + s[2] if s[2] else "")).strip()
    py = "%s/scripts/%s" % (ROOT, cmd_args)
    log = C.private_dir(cfg) / "logs" / (name + ".log")
    label = "com.mai-kit." + name
    day = "" if s[6] is None else "<key>Weekday</key><integer>%d</integer>" % ((s[6] + 1) % 7)   # launchd: 0 and 7 = Sunday, 1 = Monday
    plist = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<plist version=\"1.0\"><dict>\n<key>Label</key><string>%s</string>\n<key>ProgramArguments</key><array>"
             "<string>%s</string>%s</array>\n<key>StartCalendarInterval</key><dict>%s<key>Hour</key><integer>%d</integer><key>Minute</key><integer>%d</integer></dict>\n"
             "<key>StandardOutPath</key><string>%s</string><key>StandardErrorPath</key><string>%s</string>\n</dict></plist>"
             % (label, xml_escape(sys.executable or "/usr/bin/python3"), "".join("<string>%s</string>" % xml_escape(a) for a in [str(ROOT / "scripts" / s[1])] + s[2].split()), day, s[4], s[5], xml_escape(str(log)), xml_escape(str(log))))
    days = "DAILY" if s[6] is None else "WEEKLY /d " + ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][s[6]]
    bs = lambda x: str(x).replace("/", "\\")
    win = 'schtasks /Create /TN "mai-kit %s" /F /SC %s /ST %02d:%02d /TR "cmd /c py -3 -X utf8 \\"%s\\" %s >> \\"%s\\" 2>&1"' % (
        name, days, s[4], s[5], bs(ROOT / "scripts" / s[1]), s[2], bs(log))
    if name in PACKET:
        routine = "In the Claude desktop app, Scheduled > New: %s. Prompt: \"Run Prompts/%s.md from my vault (run scripts/day_packet.py %s first).\"" % (s[3], name, name)
    else:
        routine = "In the Claude desktop app, Scheduled > New: %s. Prompt: \"Run `python3 scripts/%s` in %s and tell me its last lines.\"" % (s[3], cmd_args, ROOT)
    return ("%s: %s (%s)\n\nMac: save this as ~/Library/LaunchAgents/%s.plist, then run: launchctl load ~/Library/LaunchAgents/%s.plist\n%s\n\n"
            "First (both): create the log folder (Mac: mkdir -p \"%s\"; Windows: mkdir \"%s\")\n\nWindows (one line in Command Prompt): %s\n\nClaude routine: %s\n\nCheck: python3 scripts/schedules.py status   (log: %s)\n"
            % (name, s[8], s[3], label, label, plist, log.parent, log.parent, win, routine, log))


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("action", nargs="?", default="status", choices=["status", "hint", "list"])
    p.add_argument("name", nargs="?")
    args, cfg = cli.start(p, None, argv)
    if args.action == "list":
        for n, s in SCHEDULES.items():
            print("%-15s %-16s %s" % (n, s[3], s[8]))
        return 0
    if args.action == "hint":
        if args.name not in SCHEDULES:
            print("name one of: " + ", ".join(SCHEDULES))
            return 2
        print(hint(cfg, args.name))
        return 0
    rows = status(cfg)
    for n, st, _, txt in rows:
        print("%-15s %-6s %s" % (n, st, txt))
    late = [r[0] for r in rows if r[1] in ("LATE", "never")]
    print("\n%s" % ("Everything on is running on time." if not late else "Needs a look: " + ", ".join(late) + ". See TUTORIAL 3c; the build log needs no schedule."))
    return 1 if any(r[1] == "LATE" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
