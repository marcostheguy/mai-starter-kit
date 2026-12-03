"""Tests for the Claude Code hook, hook subcommand, backfill, and case-blind classify.

All hook tests run scripts/know_hook.py as a subprocess with ONE JSON event
on stdin per invocation, as Claude Code does.
"""
import contextlib
import datetime
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kitlib import config as C  # noqa: E402
import know_report  # noqa: E402
import know_backfill  # noqa: E402


class HookScriptTests(unittest.TestCase):
    """Test the know_hook.py script via subprocess — one event per call."""

    def _run_hook(self, event, know_dir, env=None):
        """Run the hook with ONE JSON event on stdin. Returns (rc, stdout, stderr)."""
        hook_script = ROOT / "scripts" / "know_hook.py"
        r = subprocess.run(
            [sys.executable, str(hook_script), "--know-dir", str(know_dir)],
            input=json.dumps(event), capture_output=True, text=True, timeout=10,
            env=env,
        )
        return r.returncode, r.stdout, r.stderr

    def test_help_does_not_wait_for_stdin(self):
        """--help with an open, never-closed stdin pipe answers at once (it used to hang)."""
        hook_script = ROOT / "scripts" / "know_hook.py"
        p = subprocess.Popen([sys.executable, str(hook_script), "--help"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            rc = p.wait(timeout=10)          # stdin stays open: only the --help path can return here
            out = p.stdout.read()
        finally:
            if p.poll() is None:
                p.kill()
            for f in (p.stdin, p.stdout, p.stderr):
                f.close()
        self.assertEqual(rc, 0)
        self.assertIn("mai_know hook", out)

    def _read_cards(self, know_dir):
        """Read today's cards from know_dir. Returns list of dicts."""
        today = datetime.date.today().isoformat()
        card_file = pathlib.Path(know_dir) / ("%s.jsonl" % today)
        if not card_file.exists():
            return []
        return [json.loads(l) for l in card_file.read_text().splitlines() if l.strip()]

    # --- 7 event types each write a card ---

    def test_session_start_writes_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "SessionStart", "session_id": "abc123",
                     "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            self.assertEqual(rc, 0)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["source"], "hook")
            self.assertEqual(cards[0]["type"], "routing_card")

    def test_session_end_writes_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "SessionEnd", "session_id": "xyz",
                     "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            self.assertEqual(rc, 0)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["source"], "hook")

    def test_user_prompt_writes_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                     "cwd": "/tmp", "prompt": "do something"}
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["source"], "hook")
            self.assertEqual(cards[0]["kind"], "message")
            self.assertEqual(cards[0]["owner"], "user")

    def test_tool_use_writes_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Read",
                "tool_input": {"file_path": "doc.md"},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["source"], "hook")
            self.assertEqual(cards[0]["kind"], "file")

    def test_tool_failure_writes_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {
                "hook_event_name": "PostToolUseFailure",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Bash",
                "tool_input": {"command": "false"},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["note"], "failed")

    def test_stop_writes_receipt_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "Stop", "session_id": "s1", "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["kind"], "receipt")

    def test_subagent_stop_writes_receipt_card(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "SubagentStop", "session_id": "s1",
                     "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]["kind"], "receipt")

    # --- OFF file ---

    def test_OFF_file_blocks_writing(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            know_dir.mkdir(parents=True, exist_ok=True)
            (know_dir / "OFF").touch()
            event = {"hook_event_name": "SessionStart", "session_id": "x",
                     "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            self.assertEqual(rc, 0)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 0)

    # --- Canary tests: sensitive content never reaches written files ---

    def test_canary_prompt_never_appears(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                     "cwd": "/tmp", "prompt": "my key is <<redacted:sk-1234>>"}
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                content = json.dumps(cards)
                self.assertNotIn("<<redacted:sk-1234>>", content)
                self.assertNotIn("sk-ant-", content)

    def test_canary_tool_input_never_appears(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Bash",
                "tool_input": {"command": "curl -H 'API_KEY=abcd1234' https://x.com"},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                content = json.dumps(cards).lower()
                self.assertNotIn("api_key=abcd1234", content)

    def test_canary_url_path_never_appears(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "WebFetch",
                "tool_input": {"url": "https://x.com/secret/path?token=abc"},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                content = json.dumps(cards).lower()
                self.assertNotIn("secret/path", content)
                self.assertNotIn("token=abc", content)

    def test_api_key_canary_never_appears(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Bash",
                "tool_input": {"command": "API_KEY=sk-abc123 curl https://api.x.com"},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                content = json.dumps(cards).lower()
                self.assertNotIn("sk-abc123", content)

    # --- Nothing outside know_dir ---

    def test_nothing_written_outside_know_dir(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            outside_dir = pathlib.Path(t) / "other"
            outside_dir.mkdir()
            event = {"hook_event_name": "SessionStart", "session_id": "x",
                     "cwd": "/tmp"}
            self._run_hook(event, know_dir)
            for f in outside_dir.iterdir():
                self.fail("unexpected file outside know_dir: %s" % f)
            cards = self._read_cards(know_dir)
            self.assertTrue(len(cards) >= 1)

    # --- Case-blind never folder ---

    def test_case_blind_never_folder_hides_path(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            know_dir.mkdir(parents=True, exist_ok=True)
            classes = {str(know_dir / "never"): "never"}
            (know_dir / "classes.json").write_text(json.dumps(classes))
            # Use absolute path under know_dir so classification matches
            secret_path = str(know_dir / "NEVER" / "secret" / "doc.md")
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Read",
                "tool_input": {"file_path": secret_path},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                self.assertEqual(cards[0]["privacy_class"], "never")
                content = json.dumps(cards).lower()
                self.assertNotIn("secret/doc.md", content)

    def test_case_blind_mixed_caps(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            know_dir.mkdir(parents=True, exist_ok=True)
            classes = {str(know_dir / "Private"): "personal"}
            (know_dir / "classes.json").write_text(json.dumps(classes))
            file_path = str(know_dir / "PRIVATE" / "data.csv")
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "Read",
                "tool_input": {"file_path": file_path},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                self.assertEqual(cards[0]["privacy_class"], "personal")

    # --- Windows paths ---

    def test_windows_path_under_never_hidden(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            know_dir.mkdir(parents=True, exist_ok=True)
            classes = {str(know_dir / "never"): "never"}
            (know_dir / "classes.json").write_text(json.dumps(classes))
            file_path = str(know_dir / "NEVER" / "sub" / "secret.txt")
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "C:\\Users\\test",
                "tool_name": "Read",
                "tool_input": {"file_path": file_path},
            }
            rc, _, _ = self._run_hook(event, know_dir)
            cards = self._read_cards(know_dir)
            if cards:
                self.assertEqual(cards[0]["privacy_class"], "never")
                content = json.dumps(cards).lower()
                self.assertNotIn("secret.txt", content)

    def test_windows_never_prefix_with_env(self):
        """Windows-style path under never prefix with MAI_KNOW_WINDOWS=1."""
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            know_dir.mkdir(parents=True, exist_ok=True)
            classes = {str(know_dir / "never"): "never"}
            (know_dir / "classes.json").write_text(json.dumps(classes))
            file_path = str(know_dir / "NEVER" / "windows" / "file.txt")
            event = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "C:\\Users\\test",
                "tool_name": "Read",
                "tool_input": {"file_path": file_path},
            }
            env = os.environ.copy()
            env["MAI_KNOW_WINDOWS"] = "1"
            rc, _, _ = self._run_hook(event, know_dir, env=env)
            cards = self._read_cards(know_dir)
            if cards:
                self.assertEqual(cards[0]["privacy_class"], "never")
                content = json.dumps(cards).lower()
                self.assertNotIn("file.txt", content)

    # --- PowerShell equals Bash ---

    def test_powershell_equals_bash(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            # PowerShell
            event_ps = {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "cwd": "/tmp",
                "tool_name": "PowerShell",
                "tool_input": {"command": "Get-ChildItem"},
            }
            self._run_hook(event_ps, know_dir)
            cards_ps = self._read_cards(know_dir)
            self.assertEqual(len(cards_ps), 1)
            self.assertEqual(cards_ps[0]["kind"], "code")

            # Bash — same kind
            know_dir2 = pathlib.Path(t) / "k2"
            event_bash = {
                "hook_event_name": "PostToolUse",
                "session_id": "s2",
                "cwd": "/tmp",
                "tool_name": "Bash",
                "tool_input": {"command": "ls"},
            }
            self._run_hook(event_bash, know_dir2)
            today = datetime.date.today().isoformat()
            card_file = pathlib.Path(know_dir2) / ("%s.jsonl" % today)
            cards_bash = [json.loads(l) for l in card_file.read_text().splitlines() if l.strip()]
            self.assertEqual(len(cards_bash), 1)
            self.assertEqual(cards_bash[0]["kind"], "code")

    # --- Unknown event exits 0 with no card ---

    def test_unknown_event_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            know_dir = pathlib.Path(t) / "k"
            event = {"hook_event_name": "SomeUnknownEvent", "session_id": "x",
                     "cwd": "/tmp"}
            rc, _, _ = self._run_hook(event, know_dir)
            self.assertEqual(rc, 0)
            cards = self._read_cards(know_dir)
            self.assertEqual(len(cards), 0)


class KnowReportHookTests(unittest.TestCase):
    """Test the know_report.py hook subcommand."""

    def _make_cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        (vault / "Inbox").mkdir(parents=True)
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
            "know": {
                "default_class": "personal",
                "classes": {"Journal/": "personal", "Raw/": "public",
                            "never/": "never"},
                "routes": {"public": "cloud", "personal": "local",
                           "health": "none", "never": "none", "unknown": "local"},
            },
            "models": {"classifier_provider": "ai", "classifier_model": "x"},
        })
        p = pathlib.Path(tmp) / "config.toml"
        p.write_text(
            '[paths]\nvault = "%s"\nprivate_dir = "%s"\n[know]\n'
            'default_class = "personal"\n'
            '[know.classes]\n"Journal/" = "personal"\n"Raw/" = "public"\n'
            '"never/" = "never"\n'
            '[know.routes]\npublic = "cloud"\npersonal = "local"\n'
            'health = "none"\nnever = "none"\nunknown = "local"\n'
            '[models]\nclassifier_provider = "ai"\nclassifier_model = "x"\n'
            % (vault, priv))
        return cfg, vault, p

    def test_hook_writes_classes_json(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, config_path = self._make_cfg(t)
            buf_out = io.StringIO()
            with contextlib.redirect_stdout(buf_out):
                rc = know_report.main(["--config", str(config_path), "hook"])
            self.assertEqual(rc, 0)
            pdir = C.private_dir(cfg)
            classes_path = pdir / "know" / "classes.json"
            self.assertTrue(classes_path.exists())
            classes = json.loads(classes_path.read_text())
            self.assertIsInstance(classes, dict)
            vault_str = str(vault).replace("\\", "/")
            self.assertIn(vault_str + "/Journal", classes)
            self.assertIn(vault_str + "/Raw", classes)

            EXPECTED_EVENTS = ["PostToolUse", "PostToolUseFailure",
                               "UserPromptSubmit", "Stop", "SubagentStop",
                               "SessionStart", "SessionEnd"]
            output = json.loads(buf_out.getvalue())
            self.assertIsInstance(output, dict)
            self.assertIn("hooks", output)
            hooks = output["hooks"]
            for k in EXPECTED_EVENTS:
                self.assertIn(k, hooks)
                entry = hooks[k][0]["hooks"][0]  # event -> [ {hooks: [entry]} ]
                self.assertEqual(entry["type"], "command")
                self.assertIn("know_hook.py", entry["command"])
                self.assertIn("--know-dir", entry["command"])
                self.assertEqual(entry["timeout"], 5)
            # PostToolUse and PostToolUseFailure must have matcher: "*"
            for evt in ("PostToolUse", "PostToolUseFailure"):
                self.assertEqual(hooks[evt][0].get("matcher"), "*")

    def test_hook_skips_empty_classes(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, config_path = self._make_cfg(t)
            buf_out = io.StringIO()
            cfg["know"]["classes"] = {}
            with contextlib.redirect_stdout(buf_out):
                rc = know_report.main(["--config", str(config_path), "hook"])
            self.assertEqual(rc, 0)
            output = json.loads(buf_out.getvalue())
            self.assertIn("hooks", output)
            # Claude Code's shape: event -> [ {matcher?, hooks: [ {type, command, timeout} ]} ]
            for evt, groups in output["hooks"].items():
                self.assertIsInstance(groups, list, evt)
                self.assertEqual(len(groups), 1, evt)
                self.assertEqual(groups[0]["hooks"][0]["type"], "command", evt)
                self.assertIn("--know-dir", groups[0]["hooks"][0]["command"], evt)
            self.assertEqual(output["hooks"]["PostToolUse"][0]["matcher"], "*")
            self.assertNotIn("matcher", output["hooks"]["UserPromptSubmit"][0])


class BackfillTests(unittest.TestCase):
    """know_backfill.py on Claude Code's real transcript shape: <project>/<session>.jsonl,
    one JSON record per line (the old tests fed a made-up {"messages": [...]} file)."""

    def _write(self, src, rel, records):
        p = pathlib.Path(src) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in records) + "\n")
        return p

    def _prompt(self, uuid, ts, text="read the file", **extra):
        r = {"type": "user", "uuid": uuid, "sessionId": "s-1", "timestamp": ts,
             "isSidechain": False, "origin": {"kind": "human"},
             "message": {"role": "user", "content": text}}
        r.update(extra)
        return r

    def _tools(self, uuid, ts, *uses):
        return {"type": "assistant", "uuid": uuid, "sessionId": "s-1", "timestamp": ts,
                "isSidechain": False,
                "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "tu%d" % i, "name": n, "input": inp}
                    for i, (n, inp) in enumerate(uses)]}}

    def _tool_result(self, uuid, ts):
        return {"type": "user", "uuid": uuid, "sessionId": "s-1", "timestamp": ts,
                "toolUseResult": {"stdout": "x"},
                "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "tu0", "content": "SECRET-RESULT"}]}}

    def test_backfill_reads_real_transcripts(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "projects"
            out = pathlib.Path(t) / "out" / "backfill"
            self._write(src, "-Users-x-vault/s-1.jsonl", [
                {"type": "custom-title", "customTitle": "x"},
                self._prompt("u1", "2025-06-15T10:00:00", "read SECRET-PROMPT"),
                self._tools("u2", "2025-06-15T10:00:01", ("Read", {"file_path": "/secret/doc.md"}),
                            ("Bash", {"command": "pytest -q secret_tests/"})),
                self._tool_result("u3", "2025-06-15T10:00:02"),
            ])
            self._write(src, "-Users-x-other/s-2.jsonl", [self._prompt("u4", "2025-06-16T14:00:00")])
            count = know_backfill.backfill(str(src), str(out), know_dir=str(t))
            self.assertEqual(count, 4)  # 2 prompts + 2 tool calls; a tool result is not a prompt
            text = (out / "2025-06-15.jsonl").read_text()
            by_kind = {c["kind"]: c for c in map(json.loads, text.splitlines())}
            self.assertEqual(sorted(by_kind), ["code", "file", "message"])
            self.assertEqual(by_kind["file"]["input"], "file")
            self.assertEqual(by_kind["code"]["input"], "pytest")
            self.assertEqual(by_kind["message"]["owner"], "user")
            self.assertTrue(all(c["bf"] == 1 and c["task"] == "s-1" for c in by_kind.values()))
            for secret in ("SECRET-PROMPT", "SECRET-RESULT", "/secret/doc.md", "secret_tests"):
                self.assertNotIn(secret, text)
            self.assertEqual(len((out / "2025-06-16.jsonl").read_text().splitlines()), 1)

    def test_backfill_rerun_byte_identical(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "projects"
            out = pathlib.Path(t) / "out" / "backfill"
            self._write(src, "p/s-1.jsonl", [
                self._prompt("u1", "2025-01-01T09:00:00"),
                self._tools("u2", "2025-01-01T09:00:05", ("Read", {"file_path": "a"}), ("Grep", {"pattern": "b"})),
            ])
            count1 = know_backfill.backfill(str(src), str(out), know_dir=str(t))
            first = (out / "2025-01-01.jsonl").read_bytes()
            count2 = know_backfill.backfill(str(src), str(out), know_dir=str(t))
            self.assertEqual((count1, count2), (3, 3))
            self.assertEqual((out / "2025-01-01.jsonl").read_bytes(), first)  # no duplicates

    def test_backfill_utc_stamp_lands_on_local_day(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "projects"
            out = pathlib.Path(t) / "out" / "backfill"
            self._write(src, "p/s-1.jsonl", [self._prompt("u1", "2025-03-02T02:30:00.123Z")])
            local = datetime.datetime(2025, 3, 2, 2, 30, 0, tzinfo=datetime.timezone.utc).astimezone()
            self.assertEqual(know_backfill.backfill(str(src), str(out), know_dir=str(t)), 1)
            card = json.loads((out / ("%s.jsonl" % local.date().isoformat())).read_text())
            self.assertEqual(card["time"], local.replace(tzinfo=None).isoformat(timespec="seconds"))

    def test_backfill_skips_malformed_and_injected_records(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "projects"
            out = pathlib.Path(t) / "out" / "backfill"
            self._write(src, "p/s-1.jsonl", [
                "not json {",
                "[1, 2]",
                {"type": "assistant", "uuid": "a1", "timestamp": "2025-05-05T10:00:00", "message": "oops"},
                {"type": "assistant", "uuid": "a2", "timestamp": "2025-05-05T10:00:00",
                 "message": {"content": [1, "x", {"type": "tool_use"}]}},
                self._prompt("p1", None),                                      # no time: skipped, counted
                self._prompt("p2", "2025-05-05T10:00:01", "<system-reminder> x"),
                self._prompt("p3", "2025-05-05T10:00:02", "hi", isMeta=True),
                self._prompt("p4", "2025-05-05T10:00:03", "task for a helper", isSidechain=True),
                self._prompt("p5", "2025-05-05T10:00:04", "from a peer", origin={"kind": "peer"}),
                self._prompt("p6", "2025-05-05T10:00:05", "the one real prompt"),
            ])
            stats = {}
            count = know_backfill.backfill(str(src), str(out), know_dir=str(t), stats=stats)
            self.assertEqual(count, 1)
            self.assertEqual((stats["bad lines"], stats["records with no time"]), (1, 1))

    def test_backfill_rejects_bad_out(self):
        with tempfile.TemporaryDirectory() as t:
            # Not under know-dir/backfill and not temp
            self.assertFalse(know_backfill._is_allowed_out(
                "/etc/know/backfill", "/home/user/.mai-know"))
            # Under temp: allowed
            self.assertTrue(know_backfill._is_allowed_out(
                str(pathlib.Path(t) / "out" / "backfill"), str(t)))

    def test_backfill_empty_src(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "empty"
            src.mkdir()
            out = pathlib.Path(t) / "out" / "backfill"
            count = know_backfill.backfill(str(src), str(out), know_dir=str(t))
            self.assertEqual(count, 0)

if __name__ == "__main__":
    unittest.main()
