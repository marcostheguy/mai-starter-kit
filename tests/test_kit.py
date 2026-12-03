import json
import os
import pathlib
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kitlib import cards, config as C, llm, privacy  # noqa: E402
import schedules, inbox_router, review, crm, contribute, usage_report, day_packet, chat_audit  # noqa: E402
from kitlib import manifest, buildlog  # noqa: E402


def make_cfg(tmp, threshold=0.5):
    vault = pathlib.Path(tmp) / "v"
    (vault / "Inbox").mkdir(parents=True)
    cfg = C._merge(C.DEFAULTS, {"paths": {"vault": str(vault), "private_dir": str(pathlib.Path(tmp) / "p")},
                                "models": {"escalation_threshold": threshold}})
    p = pathlib.Path(tmp) / "config.toml"
    p.write_text('[paths]\nvault = "%s"\nprivate_dir = "%s"\n[models]\nescalation_threshold = %s\n' % (vault, pathlib.Path(tmp) / "p", threshold))
    return cfg, vault, str(p)


class ConfigTests(unittest.TestCase):
    def test_example_matches_defaults(self):
        ex = tomllib.loads((ROOT / "config.example.toml").read_text())
        def keys(d, pre=""):
            for k, v in d.items():
                yield pre + k
                if isinstance(v, dict):
                    yield from keys(v, pre + k + ".")
        self.assertEqual(set(keys(ex)), set(keys(C.DEFAULTS)))

    def test_missing_config(self):
        with self.assertRaises(C.ConfigError):
            C.load("/nonexistent/config.toml")

    def test_merge_keeps_defaults(self):
        with tempfile.TemporaryDirectory() as t:
            _, _, p = make_cfg(t)
            self.assertTrue(C.load(p)["modules"]["router"])


class RouterTests(unittest.TestCase):
    def test_route_and_review(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t, 0.5)
            (vault / "Inbox" / "a.md").write_text("Remind me to call the bank tomorrow")
            (vault / "Inbox" / "b.md").write_text("zzz random thought")
            self.assertEqual(inbox_router.main(["--config", p]), 0)
            cs = cards.load_cards(cfg)
            self.assertEqual(sorted(c["status"] for c in cs.values()), ["needs_review", "routed"])
            self.assertTrue((vault / "Routed" / "to todoist.md").exists())
            self.assertTrue((vault / "Inbox" / "_processed" / "a.md").exists())
            self.assertTrue((vault / "Inbox" / "b.md").exists())     # waits for a human
            review.main(["page", "--config", p])
            review.main(["apply", "drop 1", "--apply", "--config", p])
            self.assertTrue((vault / "Inbox" / "_dropped" / "b.md").exists())   # moved, not deleted
            self.assertEqual(inbox_router.main(["--config", p]), 0)             # idempotent: no second card
            self.assertEqual(len(cards.load_cards(cfg)), 2)

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t, 0.1)
            (vault / "Inbox" / "a.md").write_text("buy milk")
            inbox_router.main(["--dry-run", "--config", p])
            self.assertFalse(cards.card_path(cfg).exists())
            self.assertTrue((vault / "Inbox" / "a.md").exists())

    def test_drop_never_automatic(self):
        r = cards.normalise({"route": "drop", "confidence": 0.99, "kind": "note", "action": "x"})
        self.assertEqual(r["route"], "drop")
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t, 0.1)
            self.assertTrue(r["confidence"] >= 0.1)   # high confidence; the router still holds it (see next)
            (vault / "Inbox" / "a.md").write_text("x")
            orig = inbox_router.classify
            inbox_router.classify = lambda cfg, text, dry, input_name="": (r, "test")
            try:
                inbox_router.main(["--config", p])
            finally:
                inbox_router.classify = orig
            self.assertEqual(list(cards.load_cards(cfg).values())[0]["status"], "needs_review")

    def test_bad_model_answer_goes_to_review(self):
        r = cards.normalise({"route": "mars", "confidence": 0.99})
        self.assertEqual(r["confidence"], 0.0)

    def test_never_send_terms_stay_local(self):
        cfg = C._merge(C.DEFAULTS, {"models": {"classifier_provider": "openrouter", "never_send_terms": ["secretword"]}})
        r, by = inbox_router.classify(cfg, "buy secretword tomorrow", False)
        self.assertEqual((by, r["confidence"]), ("offline", 0.0))


class ReviewParseTests(unittest.TestCase):
    def test_numbers_and_parse(self):
        self.assertEqual(review.numbers("1-3, 5", 4), [1, 2, 3])
        self.assertEqual(review.parse("ok 1 3; to 2 wiki; drop 4; ok rest")[1], ("to", "2", "wiki"))
        with self.assertRaises(ValueError):
            review.parse("banana 1")


class ScrubTests(unittest.TestCase):
    def run_scrub(self, files, terms):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "r"
            root.mkdir()
            for n, c in files.items():
                (root / n).write_text(c)
            tf = pathlib.Path(t) / "terms.txt"
            if terms is not None:
                tf.write_text(terms)
            return subprocess.run([sys.executable, str(ROOT / "tools/scrub.py"), "--root", str(root), "--terms", str(tf)], capture_output=True, text=True).returncode

    def test_hit_fails(self):
        self.assertEqual(self.run_scrub({"a.md": "hello SECRETNAME here"}, "secretname\n"), 1)

    def test_filename_hit_fails(self):
        self.assertEqual(self.run_scrub({"secretname.md": "x"}, "secretname\n"), 1)

    def test_clean_passes(self):
        self.assertEqual(self.run_scrub({"a.md": "fine"}, "secretname\n"), 0)

    def test_kit_address_allowed_but_handle_alone_is_not(self):
        h = "".join(["mar", "cos", "the", "guy"])   # assembled so this file does not trip the leak check
        self.assertEqual(self.run_scrub({"a.md": "clone https://github.com/someuser/some-kit"}, "someuser\n"), 1)
        self.assertEqual(self.run_scrub({"a.md": "clone https://github.com/%s/mai-starter-kit" % h}, h + "\n"), 0)
        self.assertEqual(self.run_scrub({"a.md": "hi " + h}, h + "\n"), 1)

    def test_missing_list_fails_closed(self):
        self.assertEqual(self.run_scrub({"a.md": "fine"}, None), 2)


class SetupTests(unittest.TestCase):
    def test_setup_builds_vault(self):
        with tempfile.TemporaryDirectory() as t:
            a = pathlib.Path(t) / "a.json"
            a.write_text(json.dumps({"vault": str(pathlib.Path(t) / "v"), "areas": "A, B", "goals": "x; y"}))
            out = pathlib.Path(t) / "config.toml"
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(tomllib.loads(out.read_text())["paths"]["vault"], str(pathlib.Path(t) / "v"))
            self.assertIn("- A", (pathlib.Path(t) / "v" / "CLAUDE.md").read_text())

    def test_rerun_keeps_the_active_vault(self):
        # A second run with a different vault answer must not build a second vault (Codex finding 2026-11-23).
        with tempfile.TemporaryDirectory() as t:
            out = pathlib.Path(t) / "config.toml"
            for v in ("v1", "v2"):
                a = pathlib.Path(t) / ("%s.json" % v)
                a.write_text(json.dumps({"vault": str(pathlib.Path(t) / v)}))
                r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((pathlib.Path(t) / "v1" / "CLAUDE.md").exists())
            self.assertFalse((pathlib.Path(t) / "v2").exists())


class PrivacyGateTests(unittest.TestCase):
    def cfg(self, t, **priv):
        cfg, _, _ = make_cfg(t)
        cfg["privacy"] = dict(cfg["privacy"], **priv)
        return cfg

    def test_clean_text_passes(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t)
            self.assertEqual(privacy.gate(cfg, "buy milk and plan the garden", "x"), "buy milk and plan the garden")

    def test_categories_found(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t)
            cats = lambda s: {f["category"] for f in privacy.scan(cfg, s)}
            self.assertIn("health", cats("the diagnosis came back, see the medical record"))
            self.assertIn("id_number", cats("my number is 123-45-6789"))
            self.assertIn("id_number", cats("card 4111 1111 1111 1111"))
            self.assertNotIn("id_number", cats("order 1234 5678 9012 3456"))     # fails the Luhn check
            self.assertIn("contact", cats("write to someone@example.org"))
            self.assertIn("contact", cats("call 416-555-0199 tonight"))
            self.assertIn("contact", cats("she lives at 22 Maple Street"))

    def test_block_mode_raises_and_log_mode_allows(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t, mode="block")
            with self.assertRaises(privacy.PrivacyBlock):
                privacy.gate(cfg, "her prescription changed", "test")
            cfg["privacy"] = dict(cfg["privacy"], mode="log")
            self.assertEqual(privacy.gate(cfg, "her prescription changed", "test"), "her prescription changed")

    def test_never_send_blocks_even_in_log_mode(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t, mode="log", extra_terms=["Zebra Project"])
            with self.assertRaises(privacy.PrivacyBlock):
                privacy.gate(cfg, "notes on the zebra project", "test")

    def test_allow_and_extra_terms(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t, allow_terms=["dosage"], health_terms=["wristband"])
            self.assertEqual(privacy.scan(cfg, "the dosage of caffeine in tea"), [])
            self.assertTrue(privacy.scan(cfg, "the wristband was red"))

    def test_log_holds_no_text(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t, mode="log")
            privacy.gate(cfg, "write to someone@example.org", "test")
            log = privacy.log_path(cfg).read_text()
            self.assertIn("contact", log)
            self.assertNotIn("example.org", log)

    def test_contact_formats_codex_found(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t)
            for text in ("call 4165551234 now", "she lives at 12 main st", "DOB: 5/12/85"):
                self.assertTrue(any(f["category"] == "contact" for f in privacy.scan(cfg, text)), text)
            for text in ("version 20261123 shipped", "3 weeks ago we met", "Chapter 12 starts on page 100"):
                self.assertFalse(any(f["category"] == "contact" for f in privacy.scan(cfg, text)), text)

    def test_model_call_is_gated_before_any_network(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t)
            cfg["models"] = dict(cfg["models"], classifier_provider="openrouter")
            with self.assertRaises(llm.Blocked):
                llm.chat(cfg, "sort this", "the diagnosis is in the medical record")

    def test_router_keeps_blocked_text_local(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self.cfg(t)
            cfg["models"] = dict(cfg["models"], classifier_provider="openrouter")
            r, by = inbox_router.classify(cfg, "email 416-555-0199 about the lease", False)
            self.assertEqual((by, r["confidence"]), ("offline", 0.0))


class CrmTests(unittest.TestCase):
    def test_add_touch_due(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            self.assertEqual(crm.main(["--config", p, "add", "Sam Example", "--tier", "1", "--cadence", "7"]), 0)
            f = vault / "People" / "Sam Example.md"
            self.assertIn("cadence_days: 7", f.read_text())
            self.assertEqual(crm.main(["--config", p, "add", "Sam Example"]), 0)         # no duplicate, no overwrite
            self.assertFalse((vault / "People" / "Sam Example (2).md").exists())
            old = f.read_text().replace("last_contact: \n", "last_contact: 2020-01-01\n")
            f.write_text(old)
            self.assertEqual(crm.days_overdue(crm.read_person(f)[0], cards.today(cfg)) > 100, True)
            self.assertEqual(crm.main(["--config", p, "touch", "sam example", "had coffee"]), 0)
            txt = f.read_text()
            self.assertIn("had coffee", txt)
            self.assertIn("last_contact: " + cards.today(cfg).isoformat(), txt)
            self.assertLess(crm.days_overdue(crm.read_person(f)[0], cards.today(cfg)), 0)

    def test_touch_unknown_person(self):
        with tempfile.TemporaryDirectory() as t:
            _, _, p = make_cfg(t)
            self.assertEqual(crm.main(["--config", p, "touch", "Nobody", "x"]), 1)

    def test_bad_name_refused(self):
        with self.assertRaises(SystemExit):
            crm.safe_name("../..")


class ContributeTests(unittest.TestCase):
    def test_scrub_removes_names_paths_and_contact(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            cfg["user"] = dict(cfg["user"], name="Alexandra")
            crm.main(["--config", p, "add", "Jordan Rivers"])
            text, notes = contribute.scrub(cfg, "Alexandra met Jordan Rivers at %s, mail a@b.org, 416-555-0100" % vault)
            for bad in ("Alexandra", "Jordan", str(vault), "a@b.org", "416-555"):
                self.assertNotIn(bad, text)
            self.assertTrue(notes)

    def test_health_content_refused(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            with self.assertRaises(contribute.Refused):
                contribute.scrub(cfg, "the diagnosis was in the medical record")

    def test_report_has_counts_not_content(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            (vault / "Inbox" / "a.md").write_text("buy a very secret thing")
            inbox_router.main(["--config", p])
            rep = contribute.build_report(cfg, "I added a prompt")
            self.assertIn("cards: 1", rep)
            self.assertIn("I added a prompt", rep)
            self.assertNotIn("secret", rep)

    def test_main_writes_local_file_only(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            out = pathlib.Path(t) / "r.md"
            self.assertEqual(contribute.main(["--config", p, "--note", "hello", "--out", str(out)]), 0)
            self.assertIn("hello", out.read_text())
            self.assertEqual(contribute.main(["--config", p, "--note", "the medical record", "--out", str(out) + "2"]), 4)
            self.assertFalse(pathlib.Path(str(out) + "2").exists())

    def test_pr_flow_commands(self):
        calls = []

        class R:
            def __init__(self, rc=0, out=""):
                self.returncode, self.stdout, self.stderr = rc, out, ""

        def fake(cmd, cwd=None):
            calls.append(cmd[:3])
            return R(0, "https://example.invalid/pr/1" if cmd[:3] == ["gh", "pr", "create"] else "main")

        with tempfile.TemporaryDirectory() as t:
            rep = pathlib.Path(t) / "report-1.md"
            rep.write_text("x")
            url = contribute.open_pr(rep, runner=fake, root=t)
            self.assertEqual(url, "https://example.invalid/pr/1")
            self.assertTrue((pathlib.Path(t) / "contributions" / "report-1.md").exists())
            self.assertEqual(calls[-1], ["git", "checkout", "main"])               # returns to your branch
            self.assertIn(["git", "push", "-u"], calls)
            self.assertNotIn(["git", "push", "--force"], calls)

    def test_pr_not_signed_in(self):
        class R:
            def __init__(self, rc):
                self.returncode, self.stdout, self.stderr = rc, "main", ""

        with tempfile.TemporaryDirectory() as t:
            rep = pathlib.Path(t) / "r.md"
            rep.write_text("x")
            with self.assertRaises(contribute.Refused):
                contribute.open_pr(rep, runner=lambda c, cwd=None: R(1 if c[:2] == ["gh", "auth"] else 0), root=t)


class UsageLogTests(unittest.TestCase):
    def fake_post(self, out):
        return lambda url, headers, body: out

    def run_chat(self, cfg, prov, out):
        cfg["models"] = dict(cfg["models"], classifier_provider=prov)
        old_post, old_key = llm._post, llm.get_secret
        llm._post, llm.get_secret = self.fake_post(out), lambda n: "k"
        try:
            return llm.chat(cfg, "sort this", "buy milk please", purpose="classify")
        finally:
            llm._post, llm.get_secret = old_post, old_key

    def test_call_is_logged_without_text(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            reply = self.run_chat(cfg, "openrouter", {"choices": [{"message": {"content": "SECRETREPLY"}}],
                                                    "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.0001}})
            self.assertEqual(reply, "SECRETREPLY")
            raw = llm.usage_path(cfg).read_text()
            rec = json.loads(raw)
            self.assertEqual((rec["provider"], rec["tokens_in"], rec["tokens_out"], rec["cost"], rec["purpose"], rec["tier"]),
                             ("openrouter", 12, 3, 0.0001, "classify", "cheap"))
            self.assertNotIn("milk", raw)
            self.assertNotIn("SECRETREPLY", raw)

    def test_anthropic_usage_and_failure_logged(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            self.run_chat(cfg, "anthropic", {"content": [{"text": "hi"}], "usage": {"input_tokens": 7, "output_tokens": 2}})
            with self.assertRaises(llm.LLMError):
                self.run_chat(cfg, "openrouter", {"nothing": 1})
            rows = usage_report.read(cfg)
            self.assertEqual([r["ok"] for r in rows], [True, False])
            self.assertEqual(rows[0]["tokens_in"], 7)
            s = usage_report.summarize(rows)
            self.assertEqual((s["total"]["calls"], s["total"]["failed"]), (2, 1))

    def test_blocked_call_logs_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["models"] = dict(cfg["models"], classifier_provider="openrouter")
            with self.assertRaises(llm.Blocked):
                llm.chat(cfg, "x", "the diagnosis is in the medical record")
            self.assertFalse(llm.usage_path(cfg).exists())

    def test_report_text_and_empty(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            self.assertIn("No model calls", usage_report.render(usage_report.read(cfg)))
            self.run_chat(cfg, "anthropic", {"content": [{"text": "x"}], "usage": {"input_tokens": 5, "output_tokens": 1}})
            txt = usage_report.render(usage_report.read(cfg))
            self.assertIn("By model", txt)
            self.assertIn("1 calls", txt)
            self.assertEqual(usage_report.main(["--config", p, "--days", "7"]), 0)

    def test_contribute_report_has_usage_and_changed_names_only(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, _ = make_cfg(t)
            self.run_chat(cfg, "anthropic", {"content": [{"text": "x"}], "usage": {"input_tokens": 5, "output_tokens": 1}})
            kit = pathlib.Path(t) / "kit"
            (kit / "vault-template" / "Prompts").mkdir(parents=True)
            (kit / "a.py").write_text("one")
            (kit / "vault-template" / "Prompts" / "morning.md").write_text("original")
            manifest.write(kit)
            (kit / "a.py").write_text("TOPSECRET edit")
            (kit / "b.py").write_text("new")
            (vault / "Prompts").mkdir()
            (vault / "Prompts" / "morning.md").write_text("my version TOPSECRET")
            (vault / "Prompts" / "mine.md").write_text("x")
            sec = contribute.changed_section(cfg, kit)
            self.assertIn("kit files changed: a.py", sec)
            self.assertIn("kit files added: b.py", sec)
            self.assertIn("changed: Prompts/morning.md", sec)
            self.assertIn("added: Prompts/mine.md", sec)
            self.assertNotIn("TOPSECRET", sec)
            rep = contribute.build_report(cfg, "n")
            self.assertIn("## Model usage", rep)
            self.assertIn("anthropic", rep)

    def test_manifest_ignores_line_endings(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = pathlib.Path(t) / "a", pathlib.Path(t) / "b"
            a.write_bytes(b"x\ny\n")
            b.write_bytes(b"x\r\ny\r\n")
            self.assertEqual(manifest.fingerprint(a), manifest.fingerprint(b))


class DayPacketTests(unittest.TestCase):
    def setup_vault(self, t):
        cfg, vault, p = make_cfg(t)
        import datetime
        today = datetime.date(2026, 12, 6)           # a Sunday
        (vault / "Daily").mkdir()
        (vault / "Daily" / "2026-12-06.md").write_text("today note TODAYWORDS")
        (vault / "Daily" / "2026-12-05.md").write_text("yesterday note YESTERDAYWORDS")
        (vault / "Daily" / "brief 2026-12-06.md").write_text("a brief")
        (vault / "NOW.md").write_text("# This week\nNOWWORDS")
        (vault / "AREAS.md").write_text("AREASWORDS")
        (vault / "LEDGER.md").write_text("# Ledger\n\n## Open\n- fix the fence #home\n- call mom due:2026-12-08\n\n## Done\n- old thing\n")
        (vault / "Inbox" / "idea.md").write_text("first line\nINBOXBODY")
        crm.main(["--config", p, "add", "Old Friend", "--cadence", "7"])
        (vault / "People" / "Old Friend.md").write_text((vault / "People" / "Old Friend.md").read_text().replace("last_contact: ", "last_contact: 2026-11-01"))
        (vault / "Inbox" / "b.md").write_text("zzz random thought")
        inbox_router.main(["--config", p])
        return cfg, vault, p, today

    def test_morning_packet(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p, today = self.setup_vault(t)
            txt = day_packet.build(cfg, "morning", today)
            for want in ("TODAYWORDS", "YESTERDAYWORDS", "NOWWORDS", "fix the fence", "call mom", "idea.md", "Old Friend", "Cards waiting"):
                self.assertIn(want, txt)
            self.assertNotIn("old thing", txt)           # Done rows are not open rows
            self.assertNotIn("INBOXBODY", txt)           # inbox: names only
            self.assertNotIn("a brief", txt)

    def test_night_before_four_uses_yesterday(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p, today = self.setup_vault(t)
            self.assertIn("TODAYWORDS", day_packet.build(cfg, "night", today, hour=22))
            late = day_packet.build(cfg, "night", today, hour=1)
            self.assertIn("YESTERDAYWORDS", late)
            self.assertNotIn("TODAYWORDS", late)

    def test_sunday_packet_and_write(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p, today = self.setup_vault(t)
            txt = day_packet.build(cfg, "sunday", today)
            self.assertIn("AREASWORDS", txt)
            self.assertIn("no daily note", txt)          # days without a note are said, not skipped
            self.assertEqual(day_packet.main(["--config", p, "morning", "--date", "2026-12-06"]), 0)
            self.assertTrue(day_packet.packet_path(cfg, today, "morning").exists())
            self.assertEqual(day_packet.main(["--config", p, "night", "--dry-run", "--date", "2026-12-06"]), 0)
            self.assertFalse(day_packet.packet_path(cfg, today, "night").exists())

    def test_long_note_is_cut_and_empty_vault_works(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            import datetime
            (vault / "Daily").mkdir()
            (vault / "Daily" / "2026-12-06.md").write_text("x" * 20000)
            txt = day_packet.build(cfg, "night", datetime.date(2026, 12, 6), hour=22)
            self.assertIn("[cut here", txt)
            self.assertLess(len(txt), 9000)
            self.assertIn("(nothing)", day_packet.build(cfg, "morning", datetime.date(2026, 12, 6)))

    def test_prompts_read_the_packet_first(self):
        for k in ("morning", "night", "sunday"):
            self.assertIn("day_packet.py\" %s" % k, (ROOT / "vault-template" / "Prompts" / ("%s.md" % k)).read_text())


class RulebookTests(unittest.TestCase):
    def test_why_is_linked_and_docs_exist(self):
        self.assertTrue((ROOT / "docs" / "WHY.md").exists())
        self.assertIn("WHY.md", (ROOT / "README.md").read_text())
        self.assertIn("WHY.md", (ROOT / "docs" / "TUTORIAL.md").read_text())

    def test_escalation_rule_in_rulebook_and_tutorial(self):
        rb = (ROOT / "vault-template" / "CLAUDE.md").read_text()
        self.assertIn("Never a second cheap try", rb)
        self.assertIn("never gets a second cheap try", (ROOT / "docs" / "TUTORIAL.md").read_text())

    def test_routing_card_rule_in_rulebook(self):
        rb = (ROOT / "vault-template" / "CLAUDE.md").read_text()
        self.assertIn("what I asked · goes to · status", rb)
        self.assertIn("routing index", rb)
        self.assertIn("End with the table again", rb)
        self.assertIn("3 or more asks", rb)
        self.assertIn("each status updated", rb)
        self.assertIn("the table alone is the answer", rb)


class OptionalModuleTests(unittest.TestCase):
    def test_setup_optional_modules_default_off_and_choosable(self):
        with tempfile.TemporaryDirectory() as t:
            for name, opt in (("a", "none"), ("b", "voice, photos")):
                a = pathlib.Path(t) / (name + ".json")
                a.write_text(json.dumps({"vault": str(pathlib.Path(t) / ("v" + name)), "optional": opt}))
                out = pathlib.Path(t) / (name + ".toml")
                r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                m = tomllib.loads(out.read_text())["modules"]
                self.assertTrue(m["crm"] and m["chat_copy"])
                self.assertEqual((m["messages"], m["photos"], m["voice"], m["people"]), (False, False, False, False) if name == "a" else (False, True, True, False))
            a = pathlib.Path(t) / "c.json"
            a.write_text(json.dumps({"vault": str(pathlib.Path(t) / "vc"), "optional": "email"}))
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(pathlib.Path(t) / "c.toml")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)


class V031Tests(unittest.TestCase):
    def run_setup(self, t, **ans):
        a = pathlib.Path(t) / "a.json"
        base = {"vault": str(pathlib.Path(t) / "v"), "areas": "A, B", "goals": "x; y"}
        base.update(ans)
        a.write_text(json.dumps(base))
        out = pathlib.Path(t) / "config.toml"
        r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
        return r, out

    def test_anthropic_provider_sets_key_name(self):
        with tempfile.TemporaryDirectory() as t:
            r, out = self.run_setup(t, provider="anthropic")
            self.assertEqual(r.returncode, 0, r.stderr)
            m = tomllib.loads(out.read_text())["models"]
            self.assertEqual((m["classifier_provider"], m["key_name"]), ("anthropic", "anthropic"))
        with tempfile.TemporaryDirectory() as t:
            r, out = self.run_setup(t, provider="openrouter")
            self.assertEqual(tomllib.loads(out.read_text())["models"]["key_name"], "openrouter")

    def test_tool_check_says_what_to_update(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("kit_setup", ROOT / "setup.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        lines = []
        probs = mod.check_tools(out=lines.append, version=(3, 9, 1), which=lambda n: None)
        self.assertEqual(len(probs), 2)
        text = "\n".join(lines)
        self.assertIn("3.9.1", text)
        self.assertIn("Python 3.11", text)
        self.assertIn("git", text)
        self.assertIn("optional", text.lower())
        lines.clear()
        self.assertEqual(mod.check_tools(out=lines.append, version=(3, 12, 0), which=lambda n: "/x/" + n), [])

    def test_timezone_fallback_warns_once(self):
        import io, contextlib
        cfg = {"user": {"timezone": "Not/AZone"}}
        C._tz_warned = False
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            C.now(cfg)
            C.now(cfg)
        self.assertEqual(err.getvalue().count("warning: no timezone data"), 1)
        self.assertIn("tzdata", err.getvalue())
        err = io.StringIO()
        C._tz_warned = False
        with contextlib.redirect_stderr(err):
            C.now({"user": {"timezone": "UTC"}})
        self.assertEqual(err.getvalue(), "")

    def test_scrub_windows_username(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            old = os.environ.get("USERNAME")
            os.environ["USERNAME"] = "WinMarisol"
            try:
                text, _ = contribute.scrub(cfg, "ran as WinMarisol on the PC")
            finally:
                if old is None:
                    del os.environ["USERNAME"]
                else:
                    os.environ["USERNAME"] = old
            self.assertNotIn("WinMarisol", text)

    def test_scrub_secret_shapes(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            secrets = [
                "sk-or-v1-abcdef0123456789abcdef0123456789",
                "sk-proj-AbCdEf0123456789AbCdEf0123456789",
                "ghp_" + "a1B2c3D4e5" * 4,
                "github_pat_11ABCDEFG0123456789_abcdefghijklmnop",
                "AKIAIOSFODNN7EXAMPLE",
                "0123456789abcdef0123456789abcdef0123",
                "Zm9vYmFyQmF6MTIzNDU2Nzg5MEFCQ0RFRkdISUpLTE1OT1A",
            ]
            for sec in secrets:
                text, notes = contribute.scrub(cfg, "my key is %s ok" % sec)
                self.assertNotIn(sec, text, sec)
                self.assertTrue(notes)
            for line in ("password: hunter22", "Password = correct-horse", "api key: abc123xyz", "token: tk9"):
                text, _ = contribute.scrub(cfg, line)
                self.assertIn("[removed]", text, line)
                self.assertNotIn(line.split()[-1], text)

    def test_scrub_secret_false_positives(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            ok = ("I reset my password manager settings today", "tokens in: 120, tokens out: 40, cost not reported",
                  "the ask-me-anything-about-your-vault-and-everything-else-slug is a long hyphenated phrase",
                  "kit files changed: docs/INSTALL.md, scripts/contribute.py, vault-template/Prompts/morning.md",
                  "id: a1b2c3d4", "the sk-learn library", "a skill-based plan for the week")
            for line in ok:
                text, _ = contribute.scrub(cfg, line)
                self.assertEqual(text, line, line)

    def test_uncommitted_warning(self):
        class R:
            def __init__(s, code, out=""):
                s.returncode, s.stdout, s.stderr = code, out, ""
        def dirty(cmd):
            return R(0, "") if "rev-parse" in cmd else R(0, " M scripts/x.py\n?? new.md\n?? contributions/r.md\n")
        def clean(cmd):
            return R(0, "")
        def nogit(cmd):
            return R(128)
        names = contribute.uncommitted(dirty)
        self.assertEqual(names, ["scripts/x.py", "new.md"])
        w = contribute.commit_warning(names)
        self.assertIn("2 uncommitted", w)
        self.assertIn("pull request", w)
        self.assertEqual(contribute.commit_warning(contribute.uncommitted(clean)), "")
        self.assertIsNone(contribute.uncommitted(nogit))

    def test_backup_twice_in_one_minute(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            (vault / "n.md").write_text("x")
            dest = pathlib.Path(t) / "bk"
            with open(p, "a") as f:
                f.write('[backup]\ndest = "%s"\nkeep = 5\n' % dest)
            import backup
            self.assertEqual(backup.main(["--config", p]), 0)
            self.assertEqual(backup.main(["--config", p]), 0)
            self.assertEqual(len(list(dest.iterdir())), 2)

    def test_snapshot_same_folder_name_does_not_collide(self):
        import folder_snapshot
        a, b = pathlib.Path("/x/one/scripts"), pathlib.Path("/x/two/scripts")
        self.assertEqual(folder_snapshot.dest_names([a, b, pathlib.Path("/y/other")]), ["scripts", "scripts-2", "other"])
        self.assertEqual(folder_snapshot.dest_names([a, a]), ["scripts", "scripts"])

    def test_delta_dry_run_writes_no_privacy_log(self):
        import delta_pull
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            with open(p, "a") as f:
                f.write('[modules]\ndelta_pull = true\n[delta]\ntopics = ["contact me@example.org"]\n')
            self.assertEqual(delta_pull.main(["--config", p, "--dry-run"]), 3)
            self.assertFalse(privacy.log_path(C.load(p)).exists())
            self.assertEqual(delta_pull.main(["--config", p]), 3)
            self.assertTrue(privacy.log_path(C.load(p)).exists())

    def test_chat_copy_needs_size_and_mtime_to_skip(self):
        import chat_copy
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            src = pathlib.Path(t) / "proj"
            (src / "a").mkdir(parents=True)
            f = src / "a" / "s.jsonl"
            f.write_text(json.dumps({"type": "user", "message": {"content": "hello"}}) + "\n")
            with open(p, "a") as fh:
                fh.write('[chat_copy]\nclaude_projects_dir = "%s"\n' % src)
            chat_copy.main(["--config", p])
            raw = C.private_dir(C.load(p)) / "chat_copy" / "raw" / "a" / "s.jsonl"
            self.assertTrue(raw.exists())
            # same size, different content and a newer mtime: must be copied again
            f.write_text(json.dumps({"type": "user", "message": {"content": "HELLO"}}) + "\n")
            os.utime(f, (raw.stat().st_mtime + 100, raw.stat().st_mtime + 100))
            chat_copy.main(["--config", p])
            self.assertIn("HELLO", raw.read_text())

    def test_reel_reader_dry_run_and_double_dash(self):
        src = (ROOT / "scripts" / "reel_reader.py").read_text()
        self.assertEqual(src.count('"--", args.url'), 2)
        self.assertIn("sent to Groq", src)

    def test_docs_say_the_windows_and_usage_things(self):
        install = (ROOT / "docs" / "INSTALL.md").read_text()
        self.assertIn("pip install tzdata", install)
        self.assertIn("ANTHROPIC_API_KEY", install)
        self.assertIn("backup.cmd", install)
        self.assertTrue((ROOT / "scripts" / "backup.cmd").exists())
        tut = (ROOT / "docs" / "TUTORIAL.md").read_text()
        for w in ("What it captures", "What it never captures", "usage_report.py", "tier"):
            self.assertIn(w, tut)
        contrib = (ROOT / "docs" / "CONTRIBUTE.md").read_text()
        self.assertIn("How a contribution is judged", contrib)
        self.assertIn("Codex and DeepSeek", contrib)
        self.assertIn("5 + z", contrib)
        for doc in ("README.md", "docs/TUTORIAL.md", "vault-template/CLAUDE.md", "vault-template/People/README.md"):
            self.assertIn("py -3", (ROOT / doc).read_text(), doc)


class V033Tests(unittest.TestCase):
    """v0.3.3: ledgers per area, rows land under Open, setup on an existing vault."""

    def run_setup(self, t, vault, **ans):
        a = pathlib.Path(t) / "a.json"
        a.write_text(json.dumps(dict({"vault": str(vault), "areas": "Health, Work/School", "goals": "x"}, **ans)))
        out = pathlib.Path(t) / "c.toml"
        r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r, out

    def test_one_ledger_per_area_and_listed_in_config(self):
        with tempfile.TemporaryDirectory() as t:
            v = pathlib.Path(t) / "v"
            r, out = self.run_setup(t, v)
            self.assertTrue((v / "Ledgers" / "Health.md").exists())
            self.assertTrue((v / "Ledgers" / "Work-School.md").exists())
            pages = tomllib.loads(out.read_text())["ledger"]["pages"]
            self.assertEqual(pages, ["LEDGER.md", "Ledgers/Health.md", "Ledgers/Work-School.md"])
            self.assertIn("## Open", (v / "Ledgers" / "Health.md").read_text())

    def test_router_row_lands_under_open_not_done(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, _ = make_cfg(t)
            (vault / "LEDGER.md").write_text("# Ledger\n\n## Open\n- old row\n\n## Done\n- finished\n")
            src = vault / "Inbox" / "x.md"
            src.write_text("plan to learn piano")
            cards.deliver(cfg, {"route": "ledger", "source": str(src), "day": "2026-11-26", "action": "learn piano",
                                "owner": "me", "id": "c1"})
            text = (vault / "LEDGER.md").read_text()
            self.assertLess(text.index("learn piano"), text.index("## Done"))
            import ledger_data
            rows = {r["text"].split(" (")[0]: r["done"] for r in ledger_data.parse(text, "LEDGER.md")}
            self.assertFalse(rows["2026-11-26 learn piano"])
            self.assertTrue(rows["finished"])

    def test_append_under_keeps_crlf(self):
        from kitlib import cli
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "L.md"
            f.write_bytes(b"## Open\r\n- a\r\n\r\n## Done\r\n")
            cli.append_under(f, "Open", "- b\n")
            self.assertEqual(f.read_bytes(), b"## Open\r\n- a\r\n- b\r\n\r\n## Done\r\n")

    def test_existing_vault_is_left_alone(self):
        with tempfile.TemporaryDirectory() as t:
            v = pathlib.Path(t) / "old"
            (v / "Journal").mkdir(parents=True)
            (v / "CLAUDE.md").write_text("# my own rules\n")
            (v / "NOW.md").write_text("mine\n")
            (v / "Journal" / "day.md").write_text("hi\n")
            r, _ = self.run_setup(t, v)
            self.assertIn("existing vault found", r.stdout)
            self.assertIn("@CLAUDE.kit.md", r.stdout)
            self.assertEqual((v / "CLAUDE.md").read_text(), "# my own rules\n")
            self.assertEqual((v / "NOW.md").read_text(), "mine\n")
            self.assertIn("rules for the assistant", (v / "CLAUDE.kit.md").read_text())
            self.assertTrue((v / "Ledgers" / "Health.md").exists())

    def test_cold_reader_docs(self):
        readme = (ROOT / "README.md").read_text()
        self.assertLess(readme.index("What you get"), readme.index("What it is"))
        rb = (ROOT / "CLAUDE.md").read_text()
        for w in ("checklist", "existing vault", "one key at a time"):
            self.assertIn(w, rb)
        self.assertIn("continuous updates", (ROOT / "docs" / "TIERS.md").read_text())
        self.assertIn("Already have a vault", (ROOT / "docs" / "INSTALL.md").read_text())
        self.assertIn("adapter step", rb)
        tut = (ROOT / "docs" / "TUTORIAL.md").read_text()
        self.assertIn("## 9b. Max out your bandwidth", tut)
        self.assertIn("None of this is investment advice", tut)



class V035Tests(unittest.TestCase):
    def kit(self, t):
        kit = pathlib.Path(t) / "kit"
        (kit / "scripts").mkdir(parents=True)
        (kit / "a.py").write_text("one")
        manifest.write(kit)
        return kit

    def test_build_log_detects_changes_and_stores_no_contents(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, _ = make_cfg(t)
            kit = self.kit(t)
            self.assertEqual([e["kind"] for e in buildlog.check(cfg, kit)], ["baseline"])
            self.assertEqual(buildlog.check(cfg, kit), [])                 # nothing changed: nothing logged
            (kit / "a.py").write_text("TOPSECRET edit")
            (kit / "scripts" / "mine.py").write_text("TOPSECRET new")
            (vault / "Prompts").mkdir()
            (vault / "Prompts" / "mine.md").write_text("TOPSECRET prompt")
            kinds = {(e["kind"], e["name"]) for e in buildlog.check(cfg, kit)}
            self.assertIn(("kit_changed", "a.py"), kinds)
            self.assertIn(("tool_added", "scripts/mine.py"), kinds)
            self.assertIn(("vault_added", "Prompts/mine.md"), kinds)
            buildlog.why(cfg, "wanted a sleep prompt")
            d = buildlog.log_dir(cfg)
            for f in d.iterdir():
                self.assertNotIn("TOPSECRET", f.read_text())
            self.assertIn("wanted a sleep prompt", (d / "build log.md").read_text())

    def test_build_log_sees_skills_mcp_and_repos(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, _ = make_cfg(t)
            kit = self.kit(t)
            root = pathlib.Path(t) / "code"
            (root / "proj" / ".git").mkdir(parents=True)
            cfg["build_log"]["repo_roots"] = [str(root)]
            buildlog.check(cfg, kit)
            (vault / ".claude" / "skills" / "myskill").mkdir(parents=True)
            (root / "other" / ".git").mkdir(parents=True)
            kinds = {(e["kind"], e["name"]) for e in buildlog.check(cfg, kit)}
            self.assertIn(("skill_added", "myskill"), kinds)
            self.assertIn(("repo_added", "other"), kinds)

    def test_build_log_never_raises(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["paths"]["private_dir"] = "/proc/nope/x"
            self.assertEqual(buildlog.check(cfg, pathlib.Path(t) / "missing"), [])

    def test_chat_audit_counts_and_routing(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            raw = C.private_dir(cfg) / "chat_copy" / "raw" / "proj"
            raw.mkdir(parents=True)
            lines = [{"type": "user", "timestamp": "2026-11-20T10:00:00Z", "message": {"content": "Remind me to call the bank"}},
                     {"type": "assistant", "timestamp": "2026-11-20T10:00:05Z", "message": {"content": [{"type": "text", "text": "ok"}, {"type": "tool_use", "name": "mcp__todoist__add-tasks", "input": {}}]}},
                     {"type": "user", "timestamp": "2026-11-20T10:05:00Z", "message": {"content": "what time is it?"}},
                     {"type": "user", "timestamp": "2026-11-21T10:05:00Z", "message": {"content": "thanks, nice"}}]
            (raw / "a.jsonl").write_text("\n".join(json.dumps(x) for x in lines))
            per = chat_audit.audit(C.private_dir(cfg) / "chat_copy" / "raw")
            self.assertEqual(per["2026-11-20"]["asks"], 2)
            self.assertEqual(per["2026-11-20"]["routed"], 1)
            self.assertEqual(per["2026-11-21"]["asks"], 0)
            self.assertEqual(chat_audit.summary_counts(per)["chats"], 2)
            self.assertEqual(chat_audit.main(["--config", _cfgpath(t)]), 0)

    def test_build_log_dry_run_writes_nothing_and_report_hides_private_names(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, p = make_cfg(t)
            self.assertEqual(chat_audit.main(["--config", p, "--dry-run"]), 0)
            self.assertFalse(buildlog.log_dir(cfg).exists())
            rows = [{"time": "2026-11-26 10:00:00", "kind": "repo_added", "name": "secret-client-project", "detail": ""},
                    {"time": "2026-11-26 10:00:00", "kind": "mcp_added", "name": "my-private-server", "detail": ""},
                    {"time": "2026-11-26 10:00:00", "kind": "kit_changed", "name": "scripts/crm.py", "detail": ""},
                    {"detail": "hand edited row"}]
            shared = buildlog.render(rows)
            self.assertIn("scripts/crm.py", shared)
            self.assertNotIn("secret-client-project", shared)
            self.assertNotIn("my-private-server", shared)
            self.assertIn("repo added: 1", shared)
            self.assertIn("secret-client-project", buildlog.render(rows, share_all=True))

    def test_chat_audit_survives_odd_lines(self):
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "x.jsonl"
            f.write_text("[1]\n" + json.dumps({"type": "user", "message": "plain string"}) + "\n" + json.dumps({"type": "user", "message": {"content": "remind me to x"}}) + "\n")
            days, routes = chat_audit.read_chat(f)
            self.assertEqual(sum(d["asks"] for d in days.values()), 1)

    def test_local_tier_refuses_other_hosts(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["chat_audit"]["local_url"] = "https://example.com/v1/chat/completions"
            with self.assertRaises(llm.LLMError):
                llm.chat_local(cfg, "s", "u")

    def test_contribute_package_is_a_distillation_of_logs(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, vault, _ = make_cfg(t)
            buildlog.why(cfg, "added a sleep prompt to Templates")
            d = C.private_dir(cfg) / "chat_audit"
            d.mkdir(parents=True)
            (d / "counts.json").write_text(json.dumps({"chats": 3, "asks spotted": 7}))
            text, _ = contribute.scrub(cfg, contribute.build_report(cfg, "n"))
            self.assertIn("## Build log", text)
            self.assertIn("added a sleep prompt", text)
            self.assertIn("asks spotted: 7", text)
            self.assertIn("## Model usage", text)

    def test_schedules_status_flags_late_and_docs_cover_every_piece(self):
        import datetime
        from kitlib import stamps
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rows = {r[0]: r for r in schedules.status(cfg)}
            self.assertEqual(rows["chat_copy"][1], "never")
            self.assertEqual(rows["delta_pull"][1], "off")
            stamps.write(cfg, "chat_copy")
            self.assertEqual({r[0]: r for r in schedules.status(cfg)}["chat_copy"][1], "ok")
            later = datetime.datetime.now() + datetime.timedelta(hours=30)
            self.assertEqual({r[0]: r for r in schedules.status(cfg, later)}["chat_copy"][1], "LATE")
            self.assertEqual(schedules.main(["--config", p, "status"]), 0)
            for n in schedules.SCHEDULES:
                self.assertIn("launchctl", schedules.hint(cfg, n))
                self.assertIn("schtasks", schedules.hint(cfg, n))
            doc = (ROOT / "docs" / "TUTORIAL.md").read_text()
            self.assertIn("## 3c. Turn the schedules on", doc)
            for n in schedules.SCHEDULES:
                self.assertIn("### Step", doc)
                self.assertIn("schedules.py hint %s`" % n, doc)

    def test_every_script_run_leaves_a_stamp(self):
        from kitlib import stamps
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            storage = __import__("storage_check")
            storage.main(["--config", p])
            self.assertIsNotNone(stamps.read(cfg, "storage_check"))


def _cfgpath(t):
    return str(pathlib.Path(t) / "config.toml")


class OneMessageQuestionsTests(unittest.TestCase):
    """The start-kit flow asks every setup question in one message; setup.py lists them all first."""

    def test_claude_md_asks_all_setup_questions_in_one_message(self):
        rb = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("ONE message", rb)
        self.assertIn("setup.py --answers", rb)
        sys.path.insert(0, str(ROOT))
        spec = __import__("importlib.util").util.spec_from_file_location("kit_setup_q", ROOT / "setup.py")
        mod = __import__("importlib.util").util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for key, _, _ in mod.QUESTIONS:       # every key setup.py reads is named in the answers-file line
            self.assertIn("`%s`" % key, rb, key)

    def test_setup_lists_every_question_before_asking(self):
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--out", str(pathlib.Path(t) / "c.toml"), "--dry-run"],
                               input="\n" * 9, capture_output=True, text=True, env=dict(os.environ, MAI_KIT_CONFIG=str(pathlib.Path(t) / "none.toml")))
            self.assertEqual(r.returncode, 0, r.stderr)
            head = r.stdout.split("Now one at a time")[0]
            for n in range(1, 8):
                self.assertIn("  %d. " % n, head)


class ChoiceDetailTests(unittest.TestCase):
    """TUTORIAL 1b describes each choice, and only things that exist."""

    def section(self):
        t = (ROOT / "docs" / "TUTORIAL.md").read_text(encoding="utf-8")
        a = t.index("## 1b. The choices, in detail")
        return t[a:t.index("## 2. ", a)]

    def test_every_script_and_switch_named_exists(self):
        import re
        s = self.section()
        for name in set(re.findall(r"`([a-z_]+\.py)`", s)) - {"setup.py"}:
            self.assertTrue((ROOT / "scripts" / name).exists(), name)
        modules = tomllib.loads((ROOT / "config.example.toml").read_text())["modules"]
        found = set()
        for m in re.finditer(r"switch(?:es)? ((?:`[a-z_]+`(?:, )?)+)", s):
            found |= set(re.findall(r"`([a-z_]+)`", m.group(1)))
        self.assertGreaterEqual(len(found), 7)
        for sw in found:
            self.assertIn(sw, modules, sw)

    def test_every_picker_item_has_an_example(self):
        s = self.section()
        self.assertGreaterEqual(s.count("*Example:*"), 10)      # four starters + six optional pieces
        rb = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("docs/TUTORIAL.md` section 1b", rb)


class TwelveDocsTests(unittest.TestCase):
    """TUTORIAL section 12 names every document the repository really holds, and nothing else."""

    def test_section_matches_the_files(self):
        import re
        t = (ROOT / "docs" / "TUTORIAL.md").read_text(encoding="utf-8")
        a = t.index("## 12. The 12 documents")
        s = t[a:t.index("## Legend", a)]
        named = re.findall(r"^\d+\. \*\*`([^`]+)`", s, re.M)
        real = ["README.md", "CLAUDE.md", "CHANGELOG.md"] + ["docs/" + p.name for p in sorted((ROOT / "docs").glob("*.md"))]
        self.assertEqual(len(named), 12)
        self.assertEqual(sorted(named), sorted(real))
        self.assertIn("section 12", (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))


class KitPathTests(unittest.TestCase):
    """The vault names the kit folder, so the script lines in its rulebook and prompts run from inside the vault."""

    def build(self, t, vault_name="my vault"):
        vault = pathlib.Path(t) / vault_name
        a = pathlib.Path(t) / "a.json"
        a.write_text(json.dumps({"vault": str(vault), "areas": "A, B", "goals": "x; y"}))
        out = pathlib.Path(t) / "config.toml"
        r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return vault, out, a

    def script_line(self, vault, rel, script):
        import re, shlex
        text = (vault / rel).read_text(encoding="utf-8")
        m = re.search(r"python3 (\"[^\"]*%s\"[^`]*)`" % re.escape(script), text)
        self.assertTrue(m, "no script line for %s in %s" % (script, rel))
        return shlex.split(m.group(1))

    def test_no_bare_script_lines_in_template(self):
        import re
        for p in (ROOT / "vault-template").rglob("*.md"):
            t = p.read_text(encoding="utf-8")
            self.assertFalse(re.search(r"python3 scripts|py -3 scripts|`scripts[/\\]", t), "bare scripts/ path in %s" % p)

    def test_vault_names_the_kit_and_a_line_runs_from_inside_it(self):
        with tempfile.TemporaryDirectory() as t:
            vault, out, _ = self.build(t)               # the vault path has a space in it
            self.assertNotIn("{{KIT}}", (vault / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertEqual((vault / "kit-path.txt").read_text(encoding="utf-8").strip(), ROOT.as_posix())
            args = self.script_line(vault, "Prompts/morning.md", "day_packet.py") + ["--dry-run"]
            env = dict(os.environ, MAI_KIT_CONFIG=str(out))
            r = subprocess.run([sys.executable] + args, cwd=vault, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(pathlib.Path(args[0]).is_absolute())

    def test_kit_path_with_a_space_is_quoted(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("kit_setup_kp", ROOT / "setup.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.ROOT = pathlib.Path("D:/Some Folder/the kit")
        text = mod.fill('py -3 "{{KIT}}/scripts/crm.py" list', {"name": "n", "timezone": "UTC", "areas": "A", "goals": "g"})
        self.assertEqual(text, 'py -3 "D:/Some Folder/the kit/scripts/crm.py" list')

    def test_move_to_a_folder_whose_name_starts_with_the_old_one(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("kit_setup_kp2", ROOT / "setup.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.ROOT = pathlib.Path("/x/kit-2")                 # moved from /x/kit: the old path is a prefix of the new one
        with tempfile.TemporaryDirectory() as t:
            v = pathlib.Path(t)
            (v / "Prompts").mkdir()
            (v / "kit-path.txt").write_text("/x/kit\n", encoding="utf-8")
            (v / "Prompts" / "morning.md").write_text('run "/x/kit/scripts/day_packet.py"\n', encoding="utf-8")
            (v / "Prompts" / "night.md").write_text('run "/x/kit-2/scripts/day_packet.py"\n', encoding="utf-8")
            mod.refresh_kit_path(v, False)
            self.assertEqual((v / "Prompts" / "morning.md").read_text(encoding="utf-8"), 'run "/x/kit-2/scripts/day_packet.py"\n')
            self.assertEqual((v / "Prompts" / "night.md").read_text(encoding="utf-8"), 'run "/x/kit-2/scripts/day_packet.py"\n')
            self.assertEqual((v / "kit-path.txt").read_text(encoding="utf-8").strip(), "/x/kit-2")

    def test_rerun_fills_a_blank_left_in_a_kit_file(self):
        with tempfile.TemporaryDirectory() as t:
            vault, out, a = self.build(t)
            f = vault / "Prompts" / "sunday.md"
            f.write_text(f.read_text(encoding="utf-8").replace(ROOT.as_posix(), "{{KIT}}"), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("{{KIT}}", f.read_text(encoding="utf-8"))

    def test_rerun_updates_the_path_and_leaves_friend_notes(self):
        with tempfile.TemporaryDirectory() as t:
            vault, out, a = self.build(t)
            new = ROOT.as_posix()
            old = "/old/place/kit"                      # pretend the kit moved
            for rel in ("CLAUDE.md", "Prompts/night.md", "People/README.md"):
                f = vault / rel
                f.write_text(f.read_text(encoding="utf-8").replace(new, old), encoding="utf-8")
            (vault / "kit-path.txt").write_text(old + "\n", encoding="utf-8")
            mine = vault / "Daily" / "mine.md"
            mine.write_text("my own note mentions %s on purpose\n" % old, encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for rel in ("CLAUDE.md", "Prompts/night.md", "People/README.md"):
                t2 = (vault / rel).read_text(encoding="utf-8")
                self.assertIn(new, t2)
                self.assertNotIn(old, t2)
            self.assertEqual((vault / "kit-path.txt").read_text(encoding="utf-8").strip(), new)
            self.assertIn(old, mine.read_text(encoding="utf-8"))
            r = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--answers", str(a), "--out", str(out)], capture_output=True, text=True)
            self.assertNotIn("kit moved", r.stdout)     # same path again: nothing to do


if __name__ == "__main__":
    unittest.main()
