"""The build log: a running record, on your machine, of what you change in and around the kit.
It records NAMES and FINGERPRINTS only, never what is inside a file: kit files you changed, scripts or tools you added,
edits to your vault's Prompts/ and Templates/, new Claude skills, the names of your MCP servers, and git repos under
the folders you list in [build_log] repo_roots. cli.start() calls check() on every kit script run, so it runs without
you remembering it. Output: <private_dir>/build log/log.jsonl (one entry per change) and build log.md (readable).
check() never raises and never stops a script."""
import datetime
import json
import os
import pathlib
import re
import subprocess

from . import config as C, manifest

SKIP = {"node_modules", ".venv", "venv", "__pycache__", "Library", ".Trash"}

_SAFE_NAME_RE = re.compile(r"^[a-zA-Z0-9 _-]+$")


def _safe_project_name(name):
    """Return a filesystem-safe version of a project name."""
    safe = "".join(c if _SAFE_NAME_RE.match(c) else "_" for c in str(name))
    return safe.strip() or "unnamed"


def _escape_md(text):
    """Escape characters that have special meaning in Markdown/HTML headings."""
    text = str(text)
    # Escape HTML specials first
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Escape Markdown specials
    text = text.replace("`", "&#96;").replace("[", "&#91;").replace("]", "&#93;")
    text = text.replace("*", "&#42;").replace("_", "&#95;")
    # Escape leading #
    if text.startswith("#"):
        text = "&#35;" + text[1:]
    return text


def log_dir(cfg):
    return C.private_dir(cfg) / "build log"


def _jload(p, default):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _names(d):
    try:
        return sorted(p.name for p in pathlib.Path(d).iterdir() if not p.name.startswith("."))
    except OSError:
        return []


def mcp_names():
    """Names of MCP servers in the usual Claude config files (never their commands, urls or keys)."""
    home = pathlib.Path.home()
    files = [home / ".claude.json", home / ".claude" / "settings.json", home / ".claude" / "settings.local.json",
             home / "Library/Application Support/Claude/claude_desktop_config.json"]
    if os.environ.get("APPDATA"):
        files.append(pathlib.Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json")
    found = set()

    def walk(o, depth=0):
        if depth > 4 or not isinstance(o, dict):
            return
        m = o.get("mcpServers")
        if isinstance(m, dict):
            found.update(str(k) for k in m)
        for v in o.values():
            if isinstance(v, dict):
                walk(v, depth + 1)
    for f in files:
        walk(_jload(f, {}))
    return sorted(found)


def skill_names(cfg):
    out = set()
    for d in (C.vault(cfg) / ".claude" / "skills", C.ROOT / ".claude" / "skills", pathlib.Path.home() / ".claude" / "skills"):
        out.update(_names(d))
    return sorted(out)


def repos(cfg, depth=3):
    """{folder name: short HEAD} for git repos under [build_log] repo_roots (depth-limited)."""
    out = {}
    roots = cfg.get("build_log", {}).get("repo_roots", [])
    for root in roots if isinstance(roots, list) else []:
        root = pathlib.Path(C.expand(root))
        base = len(root.parts)
        for dp, dn, fn in os.walk(root):
            if ".git" in dn or ".git" in fn:
                head = ""
                try:
                    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=dp, capture_output=True, text=True, timeout=5).stdout.strip()
                except (OSError, subprocess.SubprocessError):
                    pass
                out[pathlib.Path(dp).name] = head
                dn[:] = []
                continue
            dn[:] = [d for d in dn if d not in SKIP and not d.startswith(".") and len(pathlib.Path(dp).parts) - base < depth]
    return out


def vault_files(cfg):
    out, v = {}, C.vault(cfg)
    for d in ("Prompts", "Templates"):
        if (v / d).is_dir():
            for p in sorted((v / d).rglob("*")):
                if p.is_file() and p.name != ".DS_Store":
                    out[p.relative_to(v).as_posix()] = manifest.fingerprint(p)
    return out


def snapshot(cfg, root=C.ROOT):
    return {"kit": manifest.scan(root), "vault": vault_files(cfg), "skills": skill_names(cfg), "mcp": mcp_names(), "repos": repos(cfg)}


def _diff(kind, old, new):
    """Entries for a name -> hash dict."""
    out = []
    for k in sorted(new):
        if k not in old:
            out.append((kind + "_added", k, ""))
        elif old[k] != new[k]:
            out.append((kind + "_changed", k, ""))
    out += [(kind + "_removed", k, "") for k in sorted(old) if k not in new]
    return out


def _setdiff(kind, old, new):
    return [(kind + "_added", k, "") for k in sorted(set(new) - set(old))] + [(kind + "_removed", k, "") for k in sorted(set(old) - set(new))]


def changes(old, new, root=C.ROOT):
    """(kind, name, detail) tuples between two snapshots. Names only."""
    ev = []
    if old is None:                      # first run: kit files are compared with what shipped, the rest is a baseline
        cmp = manifest.compare(root)
        if cmp:
            ev += [("kit_changed", n, "since shipped") for n in cmp[0]] + [("kit_added", n, "since shipped") for n in cmp[1]]
        ev.append((("baseline", "", "%d skills, %d MCP servers, %d git repos, %d vault prompts/templates" % (
            len(new["skills"]), len(new["mcp"]), len(new["repos"]), len(new["vault"])))))
        return ev
    for kind, name, d in _diff("kit", old.get("kit", {}), new["kit"]):
        top = name.split("/")[0]
        if kind == "kit_added" and top in ("scripts", "tools"):
            kind = "tool_added"
        ev.append((kind, name, d))
    ev += _diff("vault", old.get("vault", {}), new["vault"])
    ev += _setdiff("skill", old.get("skills", []), new["skills"])
    ev += _setdiff("mcp", old.get("mcp", []), new["mcp"])
    o, n = old.get("repos", {}), new["repos"]
    ev += [("repo_added", k, "") for k in sorted(set(n) - set(o))] + [("repo_removed", k, "") for k in sorted(set(o) - set(n))]
    ev += [("repo_commit", k, "") for k in sorted(set(n) & set(o)) if n[k] != o[k]]
    return ev


def _stamp():
    return datetime.datetime.now().replace(microsecond=0)


def _append(cfg, entries):
    d = log_dir(cfg)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "log.jsonl", "a", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")
    with open(d / "build log.md", "a", encoding="utf-8") as f:
        if f.tell() == 0:
            f.write("# Build log\n\nWhat changed in and around your kit, by name. Contents are never stored. Add a reason with `python3 scripts/build_log.py why \"...\"`.\n")
        day = None
        for e in entries:
            if e["time"][:10] != day:
                day = e["time"][:10]
                f.write("\n## %s\n" % day)
            f.write("- %s %s%s%s\n" % (e["time"][11:16], e["kind"].replace("_", " "), (": " + e["name"]) if e["name"] else "", (" (%s)" % e["detail"]) if e["detail"] else ""))


def check(cfg, root=C.ROOT):
    """Compare with the last snapshot, append entries, save the new snapshot. Returns the entries. Never raises."""
    if os.environ.get("MAI_KIT_NO_BUILDLOG"):
        return []
    try:
        d = log_dir(cfg)
        old = _jload(d / "snapshot.json", None)
        new = snapshot(cfg, root)
        if old is not None and old == new:
            return []
        t = _stamp().isoformat(sep=" ")
        entries = [{"time": t, "kind": k, "name": n, "detail": x} for k, n, x in changes(old, new, root)]
        d.mkdir(parents=True, exist_ok=True)
        if entries:
            _append(cfg, entries)
        tmp = d / "snapshot.json.tmp"
        tmp.write_text(json.dumps(new, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, d / "snapshot.json")
        return entries
    except Exception:                    # the log must never stop a script
        return []


def why(cfg, text, project="none", files=None, tests=None, review=None, minutes_saved=None):
    """Add a why line to the build log and write a build card. Returns the build card id if one was written."""
    detail = text.strip()
    # Scan for private content before writing to the log
    bc_id = None
    try:
        from . import privacy
        findings = privacy.scan(cfg, detail)
        if findings:
            cats = sorted({f["category"] for f in findings})
            detail = "[held: %s]" % ", ".join(cats)
    except Exception:
        detail = "[held: scan failed]"   # fail closed: if the scan can't run, the text is not kept
    e = {"time": _stamp().isoformat(sep=" "), "kind": "why", "name": "", "detail": detail}
    _append(cfg, [e])
    # Write a build card
    try:
        from . import know
        step = detail[:160]              # the scanned line, so held text never reaches the card
        bc = know.build_card(
            project=project,
            step=step,
            why=detail[:200],
            files=files or [],
            tests=tests or "none",
            review=review or "none",
            minutes_saved=minutes_saved,
        )
        bc_id = know.write(cfg, bc)
    except Exception:
        pass
    return bc_id


def _write_project_log(cfg, name):
    """Write the project's log page to <build log dir>/projects/<safe name>.md."""
    from . import know
    safe = _safe_project_name(name)
    d = log_dir(cfg) / "projects"
    d.mkdir(parents=True, exist_ok=True)
    rcs, _ = know.read_all(cfg)
    # Find build cards for this project
    bcs = [r for r in rcs if r.get("type") == "build_card" and r.get("project") == name]
    bcs.sort(key=lambda r: r.get("time", ""), reverse=True)
    lines = ["# Project: %s\n" % _escape_md(name)]
    for bc in bcs:
        step = bc.get("step", "(no step)")
        bc_id = bc.get("id", "?")
        lines.append("## %s — %s" % (step, bc.get("time", "")[:16]))
        why = bc.get("why")
        if why and why != "none":
            lines.append("Why: %s" % why)
        files = bc.get("files")
        if files:
            lines.append("Files: %s" % ", ".join(files))
        review = bc.get("review")
        if review and review != "none":
            lines.append("Review: %s" % review)
        tests = bc.get("tests")
        if tests and tests != "none":
            lines.append("Tests: %s" % tests)
        minutes = bc.get("minutes_saved")
        if minutes is not None:
            lines.append("Minutes saved: %d" % minutes)
        # Linked routing cards with class and destinations
        rc_ids = bc.get("routing_cards") or []
        if rc_ids:
            lines.append("Linked routing cards:")
            for rid in rc_ids:
                rc = next((r for r in rcs if r.get("id") == rid), None)
                if rc:
                    pc = rc.get("privacy_class", "?")
                    dests = rc.get("destinations", [])
                    dest_str = ", ".join(dests) if dests else "none"
                    lines.append("  - %s [%s] → %s" % (rid, pc, dest_str))
                else:
                    lines.append("  - %s (not found)" % rid)
        lines.append("")
    (d / ("%s.md" % safe)).write_text("\n".join(lines), encoding="utf-8")


def read(cfg, days=None):
    rows = []
    p = log_dir(cfg) / "log.jsonl"
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat() if days else ""
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and str(r.get("time", ""))[:10] >= cutoff:
            rows.append(r)
    return rows


SHARE = ("kit_", "tool_", "baseline", "why")


def render(rows, share_all=False):
    """Text for contribute: dates, kit and tool changes, and your why lines. Names of your own repos, MCP servers, skills and vault
    files stay on your machine: only their counts are shared (share_all=True is for reading your own log)."""
    if not rows:
        return "No build log entries yet."
    out, day, other = [], None, {}
    for r in rows:
        kind, t = str(r.get("kind", "")), str(r.get("time", ""))
        if not share_all and not kind.startswith(SHARE):
            other[kind] = other.get(kind, 0) + 1
            continue
        if t[:10] != day:
            day = t[:10]
            out.append("### %s" % day)
        if kind == "why":
            out.append("- why: %s" % r.get("detail", ""))
        else:
            out.append("- %s%s%s" % (kind.replace("_", " "), (": " + r["name"]) if r.get("name") else "", (" (%s)" % r["detail"]) if r.get("detail") else ""))
    if other:
        out.append("### Counts only (names stay on your machine)")
        out += ["- %s: %d" % (k.replace("_", " "), n) for k, n in sorted(other.items())]
    return "\n".join(out) or "No build log entries yet."
