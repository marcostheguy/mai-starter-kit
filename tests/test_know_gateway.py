"""Tests for block 2: the gateway writes a routing card per model call, free-text scanning,
enforce mode, build cards from why lines, and payload hashing. All made-up data, no network."""
import datetime
import json
import os
import pathlib
import sys
import tempfile
import unittest
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kitlib import config as C, know, llm, privacy, buildlog  # noqa: E402


def make_cfg(tmp, local_model=""):
    vault = pathlib.Path(tmp) / "v"
    (vault / "Inbox").mkdir(parents=True, exist_ok=True)
    priv = str(pathlib.Path(tmp) / "p")
    cfg = C._merge(C.DEFAULTS, {
        "paths": {"vault": str(vault), "private_dir": priv},
        "know": {
            "default_class": "personal",
            "classes": {"Journal/": "personal", "Raw/": "public"},
            "routes": {"public": "cloud", "personal": "local", "health": "none", "never": "none", "unknown": "local"},
            "enforce": False,
        },
        "models": {
            "classifier_provider": "openrouter",
            "classifier_model": "test-model",
            "key_name": "test",
        },
        "chat_audit": {"local_model": local_model, "local_url": "http://localhost:1234/v1/chat/completions"},
    })
    # Set up a fake key
    os.environ["TEST_API_KEY"] = "fake-key"
    p = pathlib.Path(tmp) / "config.toml"
    p.write_text('[paths]\nvault = "%s"\nprivate_dir = "%s"\n[know]\ndefault_class = "personal"\n[know.routes]\npublic = "cloud"\npersonal = "local"\nhealth = "none"\nnever = "none"\nunknown = "local"\n[models]\nclassifier_provider = "openrouter"\nclassifier_model = "test-model"\nkey_name = "test"\n[chat_audit]\nlocal_model = "%s"\n' % (vault, priv, local_model))
    return cfg, vault, str(p)


class GatewayCardTests(unittest.TestCase):
    """Test that chat() writes a routing card with the right fields."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp)
        # Mock _post to return fake data
        patcher = mock.patch("kitlib.llm._post", return_value={
            "choices": [{"message": {"content": "fake reply"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.002},
        })
        self.mock_post = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_chat_writes_card_with_gateway_source(self):
        """A successful chat() call writes one routing card with source=gateway, verification=verified."""
        result = llm.chat(self.cfg, "You are helpful", "Hello world", purpose="test")
        self.assertEqual(result, "fake reply")

        records, _ = know.read_day(self.cfg, datetime.date.today())
        rcs = [r for r in records if r.get("type") == "routing_card"]
        self.assertEqual(len(rcs), 1)
        card = rcs[0]
        self.assertEqual(card["source"], "gateway")
        self.assertEqual(card["verification"], "verified")
        self.assertEqual(card["tokens_in"], 10)
        self.assertEqual(card["tokens_out"], 5)
        self.assertAlmostEqual(card["cost"], 0.002)
        self.assertIn("cloud:", card["destinations"][0])

    def test_no_text_in_day_file(self):
        """The prompt text is never stored in the day file."""
        prompt_words = ["helpful", "Hello world"]
        llm.chat(self.cfg, "You are helpful", "Hello world", purpose="test")

        day = datetime.date.today()
        p = know._day_path(self.cfg, day)
        raw = p.read_text(encoding="utf-8")
        for word in prompt_words:
            self.assertNotIn(word, raw)

    def test_payload_hash_present(self):
        """A successful chat writes a 16-hex payload_hash."""
        llm.chat(self.cfg, "System", "User message", purpose="test")
        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        ph = card.get("payload_hash")
        self.assertIsNotNone(ph)
        self.assertEqual(len(ph), 16)
        self.assertTrue(all(c in "0123456789abcdef" for c in ph))

    def test_payload_hash_none_when_held(self):
        """A blocked call has no payload hash."""
        with mock.patch("kitlib.llm._post") as mp:
            mp.return_value = {
                "choices": [{"message": {"content": "x"}}],
                "usage": {},
            }
            with self.assertRaises(llm.Blocked):
                llm.chat(self.cfg, "System", "prescription with diagnosis in this text", purpose="test")
        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertIsNone(card.get("payload_hash"))


class GateBlockedTests(unittest.TestCase):
    """Test that a gate-blocked call writes a hold card."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_health_word_triggers_hold_card(self):
        """A prompt containing 'prescription' is blocked; card shows held counts."""
        with self.assertRaises(llm.Blocked):
            llm.chat(self.cfg, "System", "The prescription needs care", purpose="test")

        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertEqual(card["action"], "hold")
        self.assertEqual(card["destinations"], ["hold"])
        self.assertIn("health", card.get("held", {}))
        self.assertGreater(card["held"]["health"], 0)

    def test_blocked_card_has_no_tokens(self):
        """A blocked call's card has no token counts."""
        with self.assertRaises(llm.Blocked):
            llm.chat(self.cfg, "System", "prescription record", purpose="test")

        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertIsNone(card["tokens_in"])
        self.assertIsNone(card["tokens_out"])

    def test_blocked_still_raises(self):
        """The Blocked exception still propagates after writing the card."""
        with self.assertRaises(llm.Blocked):
            llm.chat(self.cfg, "System", "prescription with diagnosis", purpose="test")


class FailedCallTests(unittest.TestCase):
    """Test that a failed network call writes a partial card and still raises."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_network_error_writes_partial_card(self):
        """A failed _post writes a partial card with verification=partial."""
        with mock.patch("kitlib.llm._post", side_effect=llm.LLMError("network failure")):
            with self.assertRaises(llm.LLMError):
                llm.chat(self.cfg, "System", "Some text", purpose="test")

        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertEqual(card["verification"], "partial")

    def test_failed_call_still_raises(self):
        """The original error still propagates."""
        with mock.patch("kitlib.llm._post", side_effect=llm.LLMError("boom")):
            with self.assertRaises(llm.LLMError) as ctx:
                llm.chat(self.cfg, "System", "Text", purpose="test")
            self.assertIn("boom", str(ctx.exception))


class CardWriteFailureTests(unittest.TestCase):
    """Test that a failure to write the card does not stop the call."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp)
        patcher = mock.patch("kitlib.llm._post", return_value={
            "choices": [{"message": {"content": "fake"}}],
            "usage": {},
        })
        self.mock_post = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_write_fails_call_still_returns(self):
        """When know.write raises, the call still returns its text and usage log
        records know_write_failed."""
        with mock.patch("kitlib.know.write", side_effect=OSError("disk full")):
            result = llm.chat(self.cfg, "System", "Hello", purpose="test")
            self.assertEqual(result, "fake")
        # Check usage log has know_write_failed
        up = llm.usage_path(self.cfg)
        usage_lines = up.read_text(encoding="utf-8").strip().split("\n")
        self.assertGreater(len(usage_lines), 0)
        last = json.loads(usage_lines[-1])
        self.assertTrue(last.get("know_write_failed"))


class EnforceModeTests(unittest.TestCase):
    """Test enforce=false (default) and enforce=true behaviour."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp, local_model="llama3")

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_enforce_false_personal_goes_cloud(self):
        """With enforce=false, personal text still goes to cloud; card records route_decision."""
        with mock.patch("kitlib.llm._post", return_value={
            "choices": [{"message": {"content": "ok"}}],
            "usage": {},
        }):
            llm.chat(self.cfg, "System", "Plain text", purpose="test")
        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        # Real destination is cloud
        self.assertTrue(any(d.startswith("cloud:") for d in card["destinations"]))
        # route_decision exists (would have been local)
        self.assertIsNotNone(card.get("route_decision"))

    def test_enforce_true_personal_to_local(self):
        """With enforce=true and local model set, personal text goes to local.
        Patches the local opener (not chat_local) so the real routing logic runs."""
        self.cfg["know"]["enforce"] = True
        with mock.patch("kitlib.llm._post") as mock_cloud_post:
            # Patch the local opener to return a fake response without network
            fake_response = mock.MagicMock()
            fake_response.__enter__ = mock.MagicMock(return_value=fake_response)
            fake_response.__exit__ = mock.MagicMock(return_value=None)
            fake_response.read.return_value = json.dumps({
                "choices": [{"message": {"content": "local reply"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }).encode()
            with mock.patch.object(urllib.request.OpenerDirector, "open", return_value=fake_response):
                result = llm.chat(self.cfg, "System", "Plain text", purpose="test")
                self.assertEqual(result, "local reply")
                # Cloud _post should not have been called
                mock_cloud_post.assert_not_called()

        # Verify the card's destinations
        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertTrue(card["destinations"][0].startswith("local:"))

    def test_enforce_true_no_local_model_held(self):
        """With enforce=true and no local model, personal text is held."""
        cfg2, _, _ = make_cfg(self.tmp, local_model="")
        cfg2["know"]["enforce"] = True
        with self.assertRaises(llm.Blocked) as ctx:
            llm.chat(cfg2, "System", "Plain text", purpose="test")
        self.assertIn("route table", str(ctx.exception))

    def test_health_held_under_enforce(self):
        """Health is always held, enforce=true or not."""
        self.cfg["know"]["enforce"] = True
        with self.assertRaises(llm.Blocked):
            llm.chat(self.cfg, "System", "prescription records", purpose="test")

        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertEqual(card["action"], "hold")


class FreeTextScanTests(unittest.TestCase):
    """Test that free-text fields are scanned before writing."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
        })
        return cfg

    def test_build_card_why_with_health_word_is_held(self):
        """A why line containing a health word is stored as [held: health]."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            bc = know.build_card(
                project="test", step="added feature",
                why="the prescription record system needed fixing",
            )
            rid = know.write(cfg, bc)
            records, _ = know.read_day(cfg, datetime.date.today())
            bc2 = next(r for r in records if r.get("id") == rid)
            self.assertIn("[held: health]", bc2["why"])
            self.assertIn("health", bc2.get("held", {}))

    def test_still_needed_with_health_word_is_held(self):
        """A still_needed line with a health word is stored as [held: health]."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rx = know.receipt(
                task="check inbox",
                still_needed=["get the prescription diagnosis file"],
            )
            rid = know.write(cfg, rx)
            records, _ = know.read_day(cfg, datetime.date.today())
            rx2 = next(r for r in records if r.get("id") == rid)
            self.assertIn("[held: health]", rx2["still_needed"][0])

    def test_clean_text_passes_through(self):
        """A clean text field is unchanged."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rc = know.routing_card(task="sort inbox", note="quick check")
            self.assertEqual(rc["note"], "quick check")  # note is clean, unchanged
            self.assertEqual(rc.get("held", {}), {})


class ClassifyAuthorityAndParentsTests(unittest.TestCase):
    """Test authority and parents rules in classify()."""

    def test_third_party_never_public(self):
        """third_party or mixed authority can never be class public."""
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            # provenance says public, authority says third_party
            cls, src = know.classify(cfg, path="Raw/file.md", authority="third_party")
            # Even though Raw/ is public, third_party raises it to at least personal
            self.assertEqual(cls, "personal")

    def test_mixed_authority_never_public(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cls, src = know.classify(cfg, path="Raw/file.md", authority="mixed")
            self.assertEqual(cls, "personal")

    def test_self_authority_can_be_public(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cls, src = know.classify(cfg, path="Raw/file.md", authority="self")
            self.assertEqual(cls, "public")

    def test_child_inherits_parent_health(self):
        """A child's class is at least as strict as the strictest parent."""
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            parent = {"privacy_class": "health", "class_source": "content"}
            cls, src = know.classify(cfg, path="Raw/file.md", parents=[parent])
            self.assertEqual(cls, "health")
            self.assertEqual(src, "inherited")

    def test_multiple_parents_strictest_wins(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            p1 = {"privacy_class": "personal"}
            p2 = {"privacy_class": "never"}
            cls, src = know.classify(cfg, path="Raw/file.md", parents=[p1, p2])
            self.assertEqual(cls, "never")

    def test_strictest_function(self):
        self.assertEqual(know.strictest("public", "personal"), "personal")
        self.assertEqual(know.strictest("never", "health", "personal"), "never")
        self.assertEqual(know.strictest(), "unknown")


class ReceiptVerificationTests(unittest.TestCase):
    """Test receipt verification computation."""

    def test_all_gateway_verified(self):
        cards = [
            {"source": "gateway", "verification": "verified"},
            {"source": "gateway", "verification": "verified"},
        ]
        rx = know.receipt(task="test", cards_data=cards)
        self.assertEqual(rx["verification"], "verified")

    def test_one_assistant_partial(self):
        cards = [
            {"source": "gateway", "verification": "verified"},
            {"source": "assistant", "verification": "verified"},
        ]
        rx = know.receipt(task="test", cards_data=cards)
        self.assertEqual(rx["verification"], "partial")

    def test_no_cards_unknown(self):
        rx = know.receipt(task="test", cards_data=[])
        self.assertEqual(rx["verification"], "unknown")

    def test_default_unknown(self):
        rx = know.receipt(task="test")
        self.assertEqual(rx["verification"], "unknown")


class BuildCardFromWhyTests(unittest.TestCase):
    """Test that buildlog.why writes a build card."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        (vault / "Inbox").mkdir(parents=True, exist_ok=True)
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
            "know": {"default_class": "personal", "classes": {}, "routes": {}},
        })
        return cfg

    def test_why_writes_build_card(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            bc_id = buildlog.why(cfg, "added the know layer", project="demo",
                                 files=["know.py", "llm.py"], tests="22 pass",
                                 review="looks good", minutes_saved=30)
            self.assertIsNotNone(bc_id)
            self.assertTrue(bc_id.startswith("bc-"))

            records, _ = know.read_day(cfg, datetime.date.today())
            bcs = [r for r in records if r.get("type") == "build_card"]
            self.assertEqual(len(bcs), 1)
            bc = bcs[0]
            self.assertEqual(bc["project"], "demo")
            self.assertEqual(bc["step"], "added the know layer")
            self.assertEqual(bc["files"], ["know.py", "llm.py"])
            self.assertEqual(bc["tests"], "22 pass")
            self.assertEqual(bc["review"], "looks good")
            self.assertEqual(bc["minutes_saved"], 30)

    def test_project_log_page_no_text_leak(self):
        """The project log page never holds text from outside the step line."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            # Write a routing card first
            rc = know.routing_card(task="classify batch", project="demo",
                                   privacy_class="personal",
                                   destinations=["cloud:openrouter/test"])
            rid = know.write(cfg, rc)

            # Write a build card linked to it
            bc = know.build_card(project="demo", step="added feature", why="needed it",
                                 files=["know.py"], routing_cards=[rid])
            bc_id = know.write(cfg, bc)
            bc["routing_cards"] = [rid]
            know.link(cfg, bc_id, [rid])

            # Write project page
            buildlog._write_project_log(cfg, "demo")
            d = buildlog.log_dir(cfg) / "projects" / "demo.md"
            self.assertTrue(d.exists())
            text = d.read_text(encoding="utf-8")
            # The page should contain the step and project name
            self.assertIn("added feature", text)
            self.assertIn("demo", text)
            # Should contain the linked rc info
            self.assertIn(rid, text)
            # Should NOT contain privacy-class text from routing card body
            self.assertNotIn("classify batch", text)


class PayloadHashTests(unittest.TestCase):
    """Test payload_hash consistency and key management."""

    def test_same_text_same_hash(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            h1 = know.payload_hash(cfg, "Hello world")
            h2 = know.payload_hash(cfg, "Hello world")
            self.assertEqual(h1, h2)
            self.assertEqual(len(h1), 16)

    def test_different_text_different_hash(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            h1 = know.payload_hash(cfg, "Hello")
            h2 = know.payload_hash(cfg, "World")
            self.assertNotEqual(h1, h2)

    def test_payload_hash_none(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            self.assertIsNone(know.payload_hash(cfg, None))

    def test_different_install_different_hash(self):
        """Two different install keys produce different hashes for the same text."""
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            cfg1, _, _ = make_cfg(t1)
            cfg2, _, _ = make_cfg(t2)
            h1 = know.payload_hash(cfg1, "same text")
            h2 = know.payload_hash(cfg2, "same text")
            self.assertNotEqual(h1, h2)

    def test_key_file_created_once(self):
        """The key file is created once and reused."""
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            h1 = know.payload_hash(cfg, "test")
            key_path = know._payload_key_path(cfg)
            self.assertTrue(key_path.exists())
            mtime1 = key_path.stat().st_mtime
            h2 = know.payload_hash(cfg, "test")
            mtime2 = key_path.stat().st_mtime
            self.assertEqual(h1, h2)
            self.assertEqual(mtime1, mtime2)


class DayLineTests(unittest.TestCase):
    """Test day_line unverified count."""

    def test_unverified_count(self):
        rcs = [
            know.routing_card(task="t1", verification="verified"),
            know.routing_card(task="t2", verification="partial"),
            know.routing_card(task="t3", verification="unknown"),
        ]
        # Caller-supplied verification is ignored without cards_data → "unknown"
        rx = know.receipt(task="rx1", verification="verified")
        rx2 = know.receipt(task="rx2", verification="partial")
        line = know.day_line(rcs + [rx, rx2])
        self.assertIn("4 unverified", line)  # t2, t3, rx1, rx2 = 4 unverified

    def test_all_verified_no_banner(self):
        rcs = [
            know.routing_card(task="t1", verification="verified"),
        ]
        rx = know.receipt(task="rx1", cards_data=[
            {"source": "gateway", "verification": "verified"},
        ])
        line = know.day_line(rcs + [rx])
        self.assertNotIn("unverified", line)


class RecursiveScanTests(unittest.TestCase):
    """Test that every string value in a record is scanned, not just named fields."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
        })
        return cfg

    def test_input_field_is_scanned(self):
        """The 'input' field in a routing card is scanned."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rc = know.routing_card(task="test", input="prescription diagnosis here")
            rid = know.write(cfg, rc)
            records, _ = know.read_day(cfg, datetime.date.today())
            rc2 = next(r for r in records if r.get("id") == rid)
            self.assertIn("[held: health]", rc2["input"])
            self.assertIn("health", rc2.get("held", {}))

    def test_coverage_searched_is_scanned(self):
        """Coverage.searched[] strings are scanned."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rx = know.receipt(task="test",
                              coverage={"searched": ["prescription file", "normal file"],
                                        "found": 0, "used": 0, "skipped": []})
            rid = know.write(cfg, rx)
            records, _ = know.read_day(cfg, datetime.date.today())
            rx2 = next(r for r in records if r.get("id") == rid)
            self.assertIn("[held: health]", rx2["coverage"]["searched"][0])
            self.assertEqual(rx2["coverage"]["searched"][1], "normal file")

    def test_skip_keys_not_scanned(self):
        """id, type, time, and record-id fields are not scanned."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rc = know.routing_card(task="test", id="rc-prescription", derived_from=["rc-health"],
                                   build_card="bc-health")
            rid = know.write(cfg, rc)
            records, _ = know.read_day(cfg, datetime.date.today())
            rc2 = next(r for r in records if r.get("id") == rid)
            self.assertEqual(rc2["id"], "rc-prescription")  # not replaced
            self.assertEqual(rc2["derived_from"], ["rc-health"])  # not replaced
            self.assertEqual(rc2["build_card"], "bc-health")  # not replaced


class RouteDecisionDictTests(unittest.TestCase):
    """Test that route_decision is stored as a dict and validate accepts it."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
        })
        return cfg

    def test_route_decision_dict_validates(self):
        """A routing card with a dict route_decision passes validate."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            rc = know.routing_card(task="test", route_decision={
                "destinations": ["local:llama"], "action": "send"})
            rid = know.write(cfg, rc)
            records, _ = know.read_day(cfg, datetime.date.today())
            rc2 = next(r for r in records if r.get("id") == rid)
            self.assertIsInstance(rc2["route_decision"], dict)
            self.assertEqual(rc2["route_decision"]["action"], "send")

    def test_old_string_route_decision_is_unknown(self):
        """An old record with a string route_decision is parsed as unknown."""
        from scripts import know_report
        rd = know_report._parse_route_decision("{'destinations': ['cloud:x'], 'action': 'send'}")
        self.assertEqual(rd, {"destinations": [], "action": "unknown"})


class HashKeyTests(unittest.TestCase):
    """Test hash key creation and validation."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
        })
        return cfg

    def test_bad_key_file_raises_know_error(self):
        """A key file with < 64 hex chars raises KnowError."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            key_path = know._payload_key_path(cfg)
            key_path.parent.mkdir(parents=True, exist_ok=True)
            key_path.write_text("short", encoding="utf-8")
            with self.assertRaises(know.KnowError) as ctx:
                know.payload_hash(cfg, "test")
            self.assertIn("bad key file", str(ctx.exception))

    def test_key_permissions_on_posix(self):
        """On POSIX, a pre-created key with 0o644 ends up 0o600."""
        if os.name != "posix":
            self.skipTest("POSIX-only test")
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            key_path = know._payload_key_path(cfg)
            key_path.parent.mkdir(parents=True, exist_ok=True)
            raw = "a" * 64
            key_path.write_text(raw, encoding="utf-8")
            os.chmod(str(key_path), 0o644)
            # Should be read, chmod'd, and used
            h = know.payload_hash(cfg, "test")
            self.assertEqual(len(h), 16)
            mode = key_path.stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)

    def test_key_created_with_restrictive_perms(self):
        """A newly created key file has mode 0o600 on POSIX."""
        if os.name != "posix":
            self.skipTest("POSIX-only test")
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            h = know.payload_hash(cfg, "test")
            key_path = know._payload_key_path(cfg)
            mode = key_path.stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)

    def test_bad_key_writes_partial_card_no_hash(self):
        """A bad key file → _write_routing_card writes a card with no hash, partial verification."""
        with tempfile.TemporaryDirectory() as t:
            vault = pathlib.Path(t) / "v"
            priv = str(pathlib.Path(t) / "p")
            cfg = C._merge(C.DEFAULTS, {
                "paths": {"vault": str(vault), "private_dir": priv},
                "models": {"classifier_provider": "openrouter", "classifier_model": "x",
                           "key_name": "test"},
                "know": {"default_class": "personal", "classes": {}, "routes": {}},
            })
            os.environ["TEST_API_KEY"] = "fake"
            # Pre-create a bad key file (10 chars, not 64 hex)
            key_path = know._payload_key_path(cfg)
            key_path.parent.mkdir(parents=True, exist_ok=True)
            key_path.write_text("short-key!", encoding="utf-8")
            # Call _write_routing_card directly
            llm._write_routing_card(cfg, "sys", "user", "test", "cheap", True,
                                    destinations=["cloud:x/y"], action="send", held={},
                                    verification="verified", provider="openrouter", model="x")
            records, _ = know.read_day(cfg, datetime.date.today())
            card = [r for r in records if r.get("type") == "routing_card"][0]
            self.assertIsNone(card.get("payload_hash"))
            self.assertEqual(card["verification"], "partial")


class EnforceChatLocalTests(unittest.TestCase):
    """Test that enforce=true works for direct chat_local() calls."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.cfg, self.vault, self.config_path = make_cfg(self.tmp, local_model="llama3")
        self.cfg["know"]["enforce"] = True

    def tearDown(self):
        self._tmp.cleanup()
        os.environ.pop("TEST_API_KEY", None)

    def test_chat_local_health_is_held(self):
        """With enforce=true, chat_local() with health text raises Blocked."""
        with self.assertRaises(llm.Blocked) as ctx:
            llm.chat_local(self.cfg, "System", "prescription records", purpose="test")
        self.assertIn("route table", str(ctx.exception))

        records, _ = know.read_day(self.cfg, datetime.date.today())
        card = [r for r in records if r.get("type") == "routing_card"][0]
        self.assertEqual(card["action"], "hold")

    def test_chat_local_personal_goes_through(self):
        """With enforce=true, chat_local() with personal (clean) text proceeds."""
        fake_response = mock.MagicMock()
        fake_response.__enter__ = mock.MagicMock(return_value=fake_response)
        fake_response.__exit__ = mock.MagicMock(return_value=None)
        fake_response.read.return_value = json.dumps({
            "choices": [{"message": {"content": "ok"}}],
            "usage": {},
        }).encode()
        with mock.patch.object(urllib.request.OpenerDirector, "open", return_value=fake_response):
            result = llm.chat_local(self.cfg, "System", "Plain text", purpose="test")
            self.assertEqual(result, "ok")


class UnknownClassTests(unittest.TestCase):
    """Test that unknown classes fail closed (personal)."""

    def test_strictest_unknown_counts_as_personal(self):
        """strictest('bogus', 'public') → 'personal'."""
        self.assertEqual(know.strictest("bogus", "public"), "personal")

    def test_parent_unknown_class_makes_child_personal(self):
        """A parent with privacy_class='bogus' makes a public child at least personal."""
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            parent = {"privacy_class": "bogus"}
            cls, src = know.classify(cfg, path="Raw/file.md", parents=[parent])
            self.assertEqual(cls, "personal")
            self.assertEqual(src, "inherited")


class BuildLogScanTests(unittest.TestCase):
    """Test that why() scans text before writing to build log."""

    def _cfg(self, tmp):
        vault = pathlib.Path(tmp) / "v"
        (vault / "Inbox").mkdir(parents=True, exist_ok=True)
        priv = str(pathlib.Path(tmp) / "p")
        cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": priv},
            "know": {"default_class": "personal", "classes": {}, "routes": {}},
        })
        return cfg

    def test_why_health_word_replaced_in_detail(self):
        """A why line with a health word has the detail replaced."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            buildlog.why(cfg, "added a prescription diagnosis feature", project="test")
            rows = buildlog.read(cfg, days=1)
            why_rows = [r for r in rows if r.get("kind") == "why"]
            self.assertGreater(len(why_rows), 0)
            detail = why_rows[-1].get("detail", "")
            self.assertIn("[held: health]", detail)
            self.assertNotIn("prescription", detail)

    def test_why_clean_text_unchanged(self):
        """A why line with clean text is unchanged."""
        with tempfile.TemporaryDirectory() as t:
            cfg = self._cfg(t)
            buildlog.why(cfg, "added the know layer", project="test")
            rows = buildlog.read(cfg, days=1)
            why_rows = [r for r in rows if r.get("kind") == "why"]
            self.assertGreater(len(why_rows), 0)
            detail = why_rows[-1].get("detail", "")
            self.assertEqual(detail, "added the know layer")


class ReceiptVerificationIgnoreTests(unittest.TestCase):
    """Test that caller-supplied verification is ignored without cards_data."""

    def test_caller_verified_ignored_without_cards_data(self):
        """Caller passes verification='verified' but no cards_data → unknown."""
        rx = know.receipt(task="test", verification="verified")
        self.assertEqual(rx["verification"], "unknown")

    def test_caller_verified_honored_with_all_gateway_cards(self):
        """Caller passes verification='verified' with all gateway+verified cards → verified."""
        rx = know.receipt(task="test", verification="verified",
                          cards_data=[{"source": "gateway", "verification": "verified"}])
        self.assertEqual(rx["verification"], "verified")


class ProjectPageEscapeTests(unittest.TestCase):
    """Test that project names are escaped in headings."""

    def test_escape_md_html_chars(self):
        self.assertEqual(buildlog._escape_md("<script>"), "&lt;script&gt;")

    def test_escape_md_leading_hash(self):
        self.assertEqual(buildlog._escape_md("#heading"), "&#35;heading")

    def test_escape_md_square_brackets(self):
        escaped = buildlog._escape_md("[link]")
        self.assertNotIn("[", escaped.replace("&#91;", ""))
        self.assertNotIn("]", escaped.replace("&#93;", ""))


if __name__ == "__main__":
    unittest.main()


class ClosingFixTests(unittest.TestCase):
    """Closing fixes after the Codex re-check (2026-11-30)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        vault = pathlib.Path(self.tmp.name) / "v"
        (vault / "Inbox").mkdir(parents=True, exist_ok=True)
        self.priv = pathlib.Path(self.tmp.name) / "p"
        self.cfg = C._merge(C.DEFAULTS, {
            "paths": {"vault": str(vault), "private_dir": str(self.priv)},
            "know": {"default_class": "personal", "classes": {}, "routes": {}},
        })

    def tearDown(self):
        self.tmp.cleanup()

    def test_route_decision_string_refused(self):
        card = know.routing_card(task="t", input="x.md", route_decision={"action": "send", "destinations": ["cloud:a/b"]})
        know.validate(card)
        card["route_decision"] = "{'action': 'send'}"
        with self.assertRaises(know.KnowError):
            know.validate(card)

    def test_why_card_never_holds_the_held_text(self):
        from kitlib import buildlog
        word = "diagnosis"
        long_line = "x " * 100 + "a made-up " + word + " line"
        buildlog.why(self.cfg, long_line, project="demo")
        know_dir = self.priv / "know"
        blob = "".join(p.read_text(encoding="utf-8") for p in know_dir.glob("*.jsonl"))
        self.assertIn("build_card", blob)          # a card was written, so the next check means something
        self.assertIn("[held: health]", blob)
        self.assertNotIn(word, blob)

    def test_why_scan_failure_holds_the_line(self):
        from kitlib import buildlog, privacy
        with mock.patch.object(privacy, "scan", side_effect=RuntimeError("boom")):
            buildlog.why(self.cfg, "a made-up plain line", project="demo")
        logs = list((self.priv / "build log").rglob("*"))
        blob = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in logs if p.is_file())
        self.assertIn("[held: scan failed]", blob)
        self.assertNotIn("a made-up plain line", blob)
