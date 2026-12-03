#!/usr/bin/env python3
"""Clean-room test: copy the kit to a fresh temp folder, run setup.py non-interactively with a sample answers
file, run every script with --dry-run, run the router and review for real on the sample inbox (offline
classifier), and check the vault template (files present, no broken wikilinks, rulebook size).
Use: cleanroom_test.py [--keep]     Exit 0 = all passed.
"""
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kitlib import links  # noqa: E402

fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def run(args, cwd, env=None):
    return subprocess.run([sys.executable] + args, cwd=cwd, capture_output=True, text=True, env=env, timeout=120)


def main():
    keep = "--keep" in sys.argv
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="kit-clean-"))
    try:
        kit = tmp / "kit"
        shutil.copytree(ROOT, kit, ignore=shutil.ignore_patterns(".git", "__pycache__", "config.toml", "*.bak"))
        vault = tmp / "vault"
        answers = tmp / "answers.json"
        answers.write_text(json.dumps({"name": "Sample", "timezone": "UTC", "vault": str(vault),
                                       "areas": "Health, Work, Money", "optional": "none", "goals": "One; Two; Three", "provider": "offline"}))
        env = dict(os.environ, MAI_KIT_CONFIG=str(kit / "config.toml"))
        r = run(["setup.py", "--answers", str(answers)], kit, env)
        check(r.returncode == 0, "setup.py non-interactive")
        check((kit / "config.toml").exists(), "config.toml written")
        for f in ("CLAUDE.md", "NOW.md", "AREAS.md", "LEDGER.md", "Wiki/Index.md", "Wiki/Log.md", "Daily/README.md",
                  "Templates/Daily note.md", "Prompts/morning.md", "Prompts/night.md", "Prompts/sunday.md", "Prompts/intake.md",
                  "Raw/README.md", "Inbox/Example capture.md", "People/README.md", "Templates/Person.md"):
            check((vault / f).exists(), "vault has " + f)
        rule = (vault / "CLAUDE.md").read_text(encoding="utf-8") if (vault / "CLAUDE.md").exists() else ""
        check("{{" not in rule, "rulebook has no unfilled blanks")
        # measured with the kit path put back as the blank, so a long folder name can't fail it and the rule text can't grow unseen
        rule_text = rule.replace(kit.resolve().as_posix(), "{{KIT}}")
        check(len(rule_text) <= 6800, "rulebook text <= 6800 chars, kit path not counted (%d)" % len(rule_text))
        left = [str(p.relative_to(vault)) for p in vault.rglob("*.md") if "{{" in p.read_text(encoding="utf-8") and p.parent.name != "Templates"]
        check(not left, "no unfilled blanks in vault %s" % left)
        broken = links.check(vault)
        check(not broken, "no broken wikilinks %s" % broken[:5])
        r2 = run(["setup.py", "--answers", str(answers)], kit, env)
        check(r2.returncode == 0 and "left alone" in r2.stdout, "re-running setup leaves existing files alone")
        # The kit path: the vault names the kit, so a script line from its rulebook and prompts runs with cwd = the vault.
        check((vault / "kit-path.txt").is_file() and (vault / "kit-path.txt").read_text(encoding="utf-8").strip() == kit.resolve().as_posix(), "vault records the kit path")
        for rel, name in (("Prompts/morning.md", "day_packet.py"), ("CLAUDE.md", "backup.py"), ("CLAUDE.md", "build_log.py")):
            m = re.search(r"python3 (\"[^\"]*%s\"[^`]*)`" % re.escape(name), (vault / rel).read_text(encoding="utf-8"))
            check(bool(m), "%s has a quoted kit-path line for %s" % (rel, name))
            if m:
                parts = shlex.split(m.group(1))
                parts = [parts[0], "--help"] if name == "build_log.py" else parts + ["--dry-run"]
                rr = run(parts, vault, env)
                check(rr.returncode == 0, "%s line runs from inside the vault (%s)" % (name, (rr.stderr or rr.stdout).strip()[:100]))
        scripts = sorted((kit / "scripts").glob("*.py"))
        for s in scripts:
            h = run([str(s), "--help"], kit, env)
            check(h.returncode == 0, "%s --help" % s.name)
            args = [str(s), "--dry-run"]
            if s.name == "reel_reader.py":
                args.append("https://example.invalid/video")
            if s.name == "crm.py":
                args = [str(s), "--dry-run", "list"]
            if s.name == "day_packet.py":
                args = [str(s), "morning", "--dry-run"]
            if s.name == "review.py":
                args = [str(s), "page", "--dry-run"]
            d = run(args, kit, env)
            check(d.returncode == 0, "%s --dry-run (%s)" % (s.name, d.stderr.strip()[:100]))
        r = run(["scripts/inbox_router.py"], kit, env)
        check(r.returncode == 0 and "waiting for review" in r.stdout, "router real run on the sample inbox")
        r = run(["scripts/review.py", "page"], kit, env)
        check(r.returncode == 0 and (vault / "Review").is_dir(), "review page written")
        r = run(["scripts/review.py", "apply", "ok rest", "--apply"], kit, env)
        check(r.returncode == 0, "review apply")
        r = run(["scripts/crm.py", "add", "Sample Friend", "--tier", "1", "--cadence", "7"], kit, env)
        check(r.returncode == 0 and (vault / "People" / "Sample Friend.md").exists(), "crm add")
        r = run(["scripts/crm.py", "touch", "Sample Friend", "coffee"], kit, env)
        check(r.returncode == 0 and "coffee" in (vault / "People" / "Sample Friend.md").read_text(), "crm touch")
        r = run(["scripts/crm.py", "due"], kit, env)
        check(r.returncode == 0, "crm due")
        r = subprocess.run([sys.executable, "scripts/privacy_check.py", "-"], cwd=kit, env=env, input="she was diagnosed with something, see the medical record", capture_output=True, text=True)
        check(r.returncode == 1 and "health" in r.stdout, "privacy gate blocks health-record text")
        r = subprocess.run([sys.executable, "scripts/privacy_check.py", "-"], cwd=kit, env=env, input="buy milk", capture_output=True, text=True)
        check(r.returncode == 0, "privacy gate passes plain text")
        r = run(["scripts/contribute.py", "--note", "worked fine"], kit, env)
        check(r.returncode == 0 and "Nothing has left your computer" in r.stdout, "contribute writes a local report")
        r = run(["scripts/storage_check.py"], kit, env)
        check(r.returncode == 0 and "broken wikilinks: 0" in r.stdout, "storage_check clean")
        r = run(["tools/make_manifest.py", "--check"], kit, env)
        check(r.returncode == 0, "kit-manifest.json is current: " + r.stdout.strip()[:120])
        r = run(["scripts/usage_report.py"], kit, env)
        check(r.returncode == 0, "usage_report runs")
        terms = pathlib.Path.home() / ".mai-kit-scrub.txt"
        if terms.exists():
            r = run(["tools/scrub.py", "--root", str(kit)], kit, env)
            check(r.returncode == 0, "scrub on the copy: " + r.stdout.strip().splitlines()[-1])
        else:
            print("SKIP scrub (no term list on this machine)")
    finally:
        if keep:
            print("kept", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("ALL PASSED" if not fails else "%d FAILED" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
