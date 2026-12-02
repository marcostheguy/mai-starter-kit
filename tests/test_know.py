import datetime
import io
import json
import pathlib
import sys
import tempfile
import unittest
import contextlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kitlib import config as C, know  # noqa: E402
import know_report  # noqa: E402


def make_cfg(tmp):
    vault = pathlib.Path(tmp) / "v"
    (vault / "Inbox").mkdir(parents=True)
    priv = str(pathlib.Path(tmp) / "p")
    cfg = C._merge(C.DEFAULTS, {
        "paths": {"vault": str(vault), "private_dir": priv},
        "know": {
            "default_class": "personal",
            "classes": {"Journal/": "personal", "Raw/": "public"},
            "routes": {"public": "cloud", "personal": "local", "health": "none", "never": "none", "unknown": "local"},
        },
    })
    p = pathlib.Path(tmp) / "config.toml"
    p.write_text('[paths]\nvault = "%s"\nprivate_dir = "%s"\n[know]\ndefault_class = "personal"\n[know.classes]\n"Journal/" = "personal"\n"Raw/" = "public"\n[know.routes]\npublic = "cloud"\npersonal = "local"\nhealth = "none"\nnever = "none"\nunknown = "local"\n' % (vault, priv))
    return cfg, vault, str(p)


class ValidateTests(unittest.TestCase):
    def test_refuses_text_key_top_level(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "text": "hello"})

    def test_refuses_text_key_nested(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "coverage": {"text": "hidden"}})

    def test_refuses_body_key_in_list(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "items": [{"body": "x"}]})

    def test_refuses_overlong_input(self):
        with self.assertRaises(know.KnowError):
            know.routing_card(task="test", input="x" * 121)

    def test_refuses_overlong_note(self):
        with self.assertRaises(know.KnowError):
            know.routing_card(task="test", note="x" * 81)

    def test_refuses_bad_enum_kind(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "kind": "banana", "id": "rc-1", "time": "2026-01-01T00:00:00",
                           "task": "x", "project": "none", "input": "", "size": 0, "privacy_class": "unknown",
                           "class_source": "default", "held": {}, "destinations": [], "places": 0,
                           "action": "hold", "owner": "user", "rung": None, "confidence": None,
                           "tokens_in": None, "tokens_out": None, "cost": None, "build_card": None, "note": ""})

    def test_refuses_bad_privacy_class(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "privacy_class": "top_secret", "id": "rc-1",
                           "time": "2026-01-01T00:00:00", "task": "x", "project": "none", "input": "", "size": 0,
                           "kind": "note", "class_source": "default", "held": {}, "destinations": [], "places": 0,
                           "action": "hold", "owner": "user", "rung": None, "confidence": None,
                           "tokens_in": None, "tokens_out": None, "cost": None, "build_card": None, "note": ""})

    def test_refuses_places_mismatch(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "destinations": ["cloud:x", "local:y"], "places": 1,
                           "id": "rc-1", "time": "2026-01-01T00:00:00", "task": "x", "project": "none",
                           "input": "", "size": 0, "kind": "note", "privacy_class": "unknown",
                           "class_source": "default", "held": {}, "action": "hold", "owner": "user",
                           "rung": None, "confidence": None, "tokens_in": None, "tokens_out": None,
                           "cost": None, "build_card": None, "note": ""})

    def test_refuses_unknown_fields(self):
        with self.assertRaises(know.KnowError):
            know.routing_card(task="x", extra_field="no")

    def test_refuses_transcript_key(self):
        with self.assertRaises(know.KnowError):
            know.validate({"type": "routing_card", "transcript": "a conversation"})

    # Fix 1: case-insensitive forbidden keys
    def test_refuses_forbidden_key_case_insensitive(self):
        with self.assertRaises(know.KnowError):
            know.validate({"nested": {"Text": "x"}})

    def test_refuses_forbidden_key_upper(self):
        with self.assertRaises(know.KnowError):
            know.validate({"CONTENT": "x"})

    def test_refuses_forbidden_key_in_list_of_dicts(self):
        with self.assertRaises(know.KnowError):
            know.validate({"items": [{"Body": "x"}]})


class WriteReadTests(unittest.TestCase):
    def test_write_and_read_round_trip(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="sort inbox")
            rid = know.write(cfg, rc)
            self.assertTrue(rid.startswith("rc-"))

            day = datetime.date.today()
            records, skipped = know.read_day(cfg, day)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["task"], "sort inbox")
            self.assertEqual(skipped, 0)

    def test_latest_line_per_id_wins(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="first", id=know.new_id("rc"))
            know.write(cfg, rc)
            rc2 = dict(rc, task="second")
            know.write(cfg, rc2)
            records, skipped = know.read_day(cfg, datetime.date.today())
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["task"], "second")

    def test_missing_day_returns_empty(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            records, skipped = know.read_day(cfg, "1999-01-01")
            self.assertEqual(records, [])
            self.assertEqual(skipped, 0)

    def test_build_card_write_read(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            bc = know.build_card(project="test", step="added feature", why="needed it",
                                 files=["a.py", "b.py"], diagram="arch.svg")
            bid = know.write(cfg, bc)
            self.assertTrue(bid.startswith("bc-"))
            records, _ = know.read_day(cfg, datetime.date.today())
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["project"], "test")
            self.assertEqual(records[0]["step"], "added feature")

    def test_receipt_write_read(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rx = know.receipt(task="sort inbox", cards=["rc-1", "rc-2"],
                              still_needed=["approval from user"])
            rid = know.write(cfg, rx)
            self.assertTrue(rid.startswith("rx-"))
            records, _ = know.read_day(cfg, datetime.date.today())
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["still_needed"], ["approval from user"])

    # Fix 8: read_day skips invalid lines
    def test_read_day_skips_invalid_json(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="valid")
            know.write(cfg, rc)
            # Write a bad line directly
            day = datetime.date.today()
            p = know._day_path(cfg, day)
            with open(p, "a", encoding="utf-8") as f:
                f.write("not json\n")
            records, skipped = know.read_day(cfg, day)
            self.assertEqual(len(records), 1)
            self.assertEqual(skipped, 1)

    def test_read_day_skips_failing_validate(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="valid")
            know.write(cfg, rc)
            day = datetime.date.today()
            p = know._day_path(cfg, day)
            with open(p, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "routing_card", "text": "forbidden", "id": "bad-1"}) + "\n")
            records, skipped = know.read_day(cfg, day)
            self.assertEqual(len(records), 1)
            self.assertEqual(skipped, 1)

    def test_read_day_skips_no_id(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="valid")
            know.write(cfg, rc)
            day = datetime.date.today()
            p = know._day_path(cfg, day)
            with open(p, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "receipt", "task": "no id"}) + "\n")
            records, skipped = know.read_day(cfg, day)
            self.assertEqual(len(records), 1)
            self.assertEqual(skipped, 1)

    # Fix 9: _day_path rejects invalid input
    def test_day_path_rejects_garbage(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            with self.assertRaises(know.KnowError):
                know._day_path(cfg, "not-a-date")

    def test_day_path_rejects_bad_month(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            with self.assertRaises(know.KnowError):
                know._day_path(cfg, "2026-13-01")

    def test_day_path_accepts_valid_date(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            p = know._day_path(cfg, "2026-01-15")
            self.assertIn("2026-01-15", str(p))


class ClassifyTests(unittest.TestCase):
    def test_provenance_hit(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cls, src = know.classify(cfg, path="Raw/some/file.md")
            self.assertEqual(cls, "public")
            self.assertEqual(src, "provenance")

    def test_content_stricter_beats_provenance(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            findings = [{"category": "health", "label": "test", "count": 1}]
            # provenance says "personal" (from Journal/), content says "health" — health is stricter
            cls, src = know.classify(cfg, path="Journal/note.md", findings=findings)
            self.assertEqual(cls, "health")
            self.assertEqual(src, "content")

    def test_default_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cls, src = know.classify(cfg)
            self.assertEqual(cls, "personal")
            self.assertEqual(src, "default")

    def test_provenance_longest_match(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Raw/sub/"] = "health"
            cls, src = know.classify(cfg, path="Raw/sub/deep/file.md")
            self.assertEqual(cls, "health")
            cls2, _ = know.classify(cfg, path="Raw/other.md")
            self.assertEqual(cls2, "public")

    def test_never_send_beats_all(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Raw/"] = "public"
            findings = [{"category": "never_send", "label": "test", "count": 1}]
            cls, src = know.classify(cfg, path="Raw/file.md", findings=findings)
            self.assertEqual(cls, "never")
            self.assertEqual(src, "content")

    # Fix 3: invalid class values raise KnowError
    def test_classify_rejects_invalid_class_value(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Bad/"] = "typo"
            with self.assertRaises(know.KnowError) as ctx:
                know.classify(cfg, path="Bad/file.md")
            self.assertIn("typo", str(ctx.exception))

    # Fix 4: prefix matching by path segments
    def test_classify_prefix_whole_segment_only(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Raw"] = "personal"
            # "Raw" should NOT match "Rawish/p.md"
            cls, src = know.classify(cfg, path="Rawish/p.md")
            self.assertEqual(cls, "personal")  # default, not from Raw prefix
            self.assertEqual(src, "default")

    def test_classify_prefix_exact_match(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"] = {"Notes": "personal"}
            # "Notes" should match exactly "Notes"
            cls, src = know.classify(cfg, path="Notes")
            self.assertEqual(cls, "personal")
            self.assertEqual(src, "provenance")

    def test_classify_prefix_segment_match(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"] = {"Notes": "personal"}
            cls, src = know.classify(cfg, path="Notes/file.md")
            self.assertEqual(cls, "personal")
            self.assertEqual(src, "provenance")

    def test_classify_prefix_windows_paths(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Raw/sub"] = "health"
            cls, src = know.classify(cfg, path="Raw\\sub\\file.md")
            self.assertEqual(cls, "health")
            self.assertEqual(src, "provenance")

    def test_classify_case_blind(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"] = {"never": "personal"}
            cls, src = know.classify(cfg, path="NEVER/f.txt")
            self.assertEqual(cls, "personal")
            self.assertEqual(src, "provenance")

    def test_classify_case_blind_mixed(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["classes"]["Journal/Private"] = "health"
            cls, src = know.classify(cfg, path="journal/private/note.md")
            self.assertEqual(cls, "health")
            self.assertEqual(src, "provenance")


class RouteTests(unittest.TestCase):
    def test_personal_with_local_model(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["chat_audit"]["local_model"] = "llama3"
            dests, action = know.route(cfg, "personal", local_available=True)
            self.assertEqual(dests, ["local:llama3"])
            self.assertEqual(action, "send")

    def test_personal_without_local_model(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["chat_audit"]["local_model"] = ""
            dests, action = know.route(cfg, "personal", local_available=False)
            self.assertEqual(dests, ["hold"])
            self.assertEqual(action, "hold")

    def test_health_holds(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            dests, action = know.route(cfg, "health", local_available=True)
            self.assertEqual(dests, ["hold"])
            self.assertEqual(action, "hold")

    def test_public_to_cloud(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["models"]["classifier_provider"] = "anthropic"
            cfg["models"]["classifier_model"] = "claude-haiku"
            dests, action = know.route(cfg, "public", local_available=True)
            self.assertEqual(dests, ["cloud:anthropic/claude-haiku"])
            self.assertEqual(action, "send")

    def test_unknown_as_personal(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            dests, action = know.route(cfg, "unknown", local_available=True)
            self.assertEqual(action, "send")
            self.assertTrue(dests[0].startswith("local:"))

    # Fix 2: health and never always hold, regardless of config
    def test_health_always_holds_regardless_of_config(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["routes"]["health"] = "cloud"
            cfg["models"]["classifier_provider"] = "anthropic"
            dests, action = know.route(cfg, "health", True)
            self.assertEqual(dests, ["hold"])
            self.assertEqual(action, "hold")

    def test_never_always_holds_regardless_of_config(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["routes"]["never"] = "cloud"
            cfg["models"]["classifier_provider"] = "anthropic"
            dests, action = know.route(cfg, "never", True)
            self.assertEqual(dests, ["hold"])
            self.assertEqual(action, "hold")

    # Fix 2: unknown routes exactly like personal
    def test_unknown_routes_like_personal_no_local(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            dests, action = know.route(cfg, "unknown", local_available=False)
            # personal without local → hold
            self.assertEqual(dests, ["hold"])
            self.assertEqual(action, "hold")

    # Fix 2: invalid route value raises KnowError
    def test_route_rejects_invalid_value(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            cfg["know"]["routes"]["personal"] = "banana"
            with self.assertRaises(know.KnowError) as ctx:
                know.route(cfg, "personal", True)
            self.assertIn("banana", str(ctx.exception))


class LinkTests(unittest.TestCase):
    def test_link_sets_both_sides(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc1 = know.routing_card(task="step 1")
            rc2 = know.routing_card(task="step 2")
            bc = know.build_card(project="test", step="built it")
            rid1 = know.write(cfg, rc1)
            rid2 = know.write(cfg, rc2)
            bid = know.write(cfg, bc)

            know.link(cfg, bid, [rid1, rid2])

            # Read back and find updated records
            records, _ = know.read_day(cfg, datetime.date.today())
            updated_bc = next(r for r in records if r["id"] == bid)
            self.assertEqual(set(updated_bc["routing_cards"]), {rid1, rid2})

            updated_rc1 = next(r for r in records if r["id"] == rid1)
            self.assertEqual(updated_rc1["build_card"], bid)

    def test_link_idempotent(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="step")
            bc = know.build_card(project="p", step="s")
            rid = know.write(cfg, rc)
            bid = know.write(cfg, bc)
            know.link(cfg, bid, [rid])
            # Link again with same ids — should not duplicate
            know.link(cfg, bid, [rid])
            records, _ = know.read_day(cfg, datetime.date.today())
            updated_bc = next(r for r in records if r["id"] == bid)
            self.assertEqual(updated_bc["routing_cards"].count(rid), 1)

    # Fix 5: link raises KnowError for unknown routing card id
    def test_link_rejects_unknown_routing_card(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            bc = know.build_card(project="test", step="built it")
            bid = know.write(cfg, bc)
            with self.assertRaises(know.KnowError) as ctx:
                know.link(cfg, bid, ["rc-nonexistent"])
            self.assertIn("rc-nonexistent", str(ctx.exception))

    # Fix 5: link raises KnowError for unknown build card id
    def test_link_rejects_unknown_build_card(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="step")
            know.write(cfg, rc)
            with self.assertRaises(know.KnowError) as ctx:
                know.link(cfg, "bc-nonexistent", [rc["id"]])
            self.assertIn("bc-nonexistent", str(ctx.exception))

    # Fix 6: relinking updates old build card
    def test_relink_removes_from_old_build_card(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            rc = know.routing_card(task="step")
            bc1 = know.build_card(project="p", step="first")
            bc2 = know.build_card(project="p", step="second")
            rid = know.write(cfg, rc)
            bid1 = know.write(cfg, bc1)
            bid2 = know.write(cfg, bc2)

            # Link rc to bc1 first
            know.link(cfg, bid1, [rid])
            # Now relink to bc2
            know.link(cfg, bid2, [rid])

            records, _ = know.read_day(cfg, datetime.date.today())
            # bc1 should no longer have rid
            updated_bc1 = next(r for r in records if r["id"] == bid1)
            self.assertNotIn(rid, updated_bc1.get("routing_cards") or [])
            # bc2 should have rid
            updated_bc2 = next(r for r in records if r["id"] == bid2)
            self.assertIn(rid, updated_bc2.get("routing_cards") or [])
            # rc should point to bc2
            updated_rc = next(r for r in records if r["id"] == rid)
            self.assertEqual(updated_rc["build_card"], bid2)


class TotalsAndLineTests(unittest.TestCase):
    def test_totals_on_small_day(self):
        cards = [
            know.routing_card(task="a", privacy_class="public",
                              destinations=["cloud:openrouter/"], tokens_in=10, tokens_out=5, cost=0.001),
            know.routing_card(task="b", privacy_class="personal",
                              destinations=["local:llama"], tokens_in=20, tokens_out=10, cost=0),
            know.routing_card(task="c", privacy_class="personal",
                              destinations=["local:llama"], held={"contact": 1}),
        ]
        t = know.totals(cards)
        self.assertEqual(t["by_class"], {"public": 1, "personal": 2})
        self.assertEqual(t["by_destination"]["local:llama"], 2)
        self.assertEqual(t["by_destination"]["cloud:openrouter/"], 1)
        self.assertEqual(t["held"], {"contact": 1})
        self.assertEqual(t["tokens_in"], 30)
        self.assertEqual(t["tokens_out"], 15)
        self.assertAlmostEqual(t["cost"], 0.001)

    def test_day_line(self):
        rcs = [
            know.routing_card(task="sort inbox", privacy_class="personal",
                              destinations=["local:llama"]),
            know.routing_card(task="classify batch", privacy_class="public",
                              destinations=["cloud:openrouter/"]),
            know.routing_card(task="held item", privacy_class="health",
                              destinations=["hold"]),
        ]
        rx = know.receipt(task="sort inbox", cards=["rc-1"],
                          still_needed=["user approval"])
        line = know.day_line(rcs + [rx])
        self.assertIn("3 tasks", line)
        self.assertIn("personal", line)
        self.assertIn("public", line)
        self.assertIn("health", line)
        self.assertIn("1 coverage gap", line)

    def test_day_line_empty(self):
        self.assertEqual(know.day_line([]), "nothing recorded")


class CardMarkdownTests(unittest.TestCase):
    def test_card_markdown_has_table(self):
        rc = know.routing_card(task="sort inbox", project="kit", kind="note",
                               privacy_class="personal", action="send",
                               destinations=["local:llama"], note="quick check")
        md = know.card_markdown(rc)
        self.assertIn("### Routing Card", md)
        self.assertIn("| Task | sort inbox |", md)
        self.assertIn("| Project | kit |", md)
        self.assertIn("| Note | quick check |", md)
        self.assertIn("| Destinations | local:llama |", md)


class KnowReportScriptTests(unittest.TestCase):
    # Fix 10: capture stdout and assert text
    def test_day_command_exits_zero(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know.routing_card(task="sort inbox", project="kit")
            know.write(cfg, rc)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = know_report.main(["--config", p, "day"])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("1 tasks", out)
            self.assertIn("kit", out)

    def test_day_missing_prints_nothing_recorded(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = know_report.main(["--config", p, "day", "1999-01-01"])
            self.assertEqual(rc, 0)
            self.assertIn("nothing recorded", buf.getvalue())

    def test_day_invalid_date_exits_2(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know_report.main(["--config", p, "day", "garbage"])
            self.assertEqual(rc, 2)

    def test_project_command_exits_zero(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know.routing_card(task="step 1", project="kit")
            bc = know.build_card(project="kit", step="added know layer", why="needed it",
                                 files=["know.py", "know_report.py"], routing_cards=[rc["id"]])
            know.write(cfg, rc)
            know.write(cfg, bc)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_code = know_report.main(["--config", p, "project", "kit"])
            self.assertEqual(rc_code, 0)
            out = buf.getvalue()
            self.assertIn("added know layer", out)
            self.assertIn(rc["id"], out)

    def test_card_command_prints_table(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know.routing_card(task="sort inbox", project="kit",
                                   privacy_class="personal", destinations=["local:llama"])
            know.write(cfg, rc)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_code = know_report.main(["--config", p, "card", rc["id"]])
            self.assertEqual(rc_code, 0)
            out = buf.getvalue()
            self.assertIn("### Routing Card", out)
            self.assertIn("sort inbox", out)

    def test_card_not_found(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_code = know_report.main(["--config", p, "card", "rc-nonexistent"])
            self.assertEqual(rc_code, 1)
            self.assertIn("not found", buf.getvalue())

    # Fix 8: day command prints skipped count
    def test_day_command_prints_skipped(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know.routing_card(task="valid")
            know.write(cfg, rc)
            day = datetime.date.today()
            day_path = know._day_path(cfg, day)
            with open(day_path, "a", encoding="utf-8") as f:
                f.write("not json\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_code = know_report.main(["--config", p, "day"])
            self.assertEqual(rc_code, 0)
            out = buf.getvalue()
            self.assertIn("1 unreadable line skipped", out)

    # Fix 7: cross-day read_all for card and project
    def test_read_all_cross_day_latest_wins(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            # Write to two different day files
            day1 = "2026-01-10"
            day2 = "2026-01-11"
            # same id appears in both days
            rc_v1 = know.routing_card(task="v1", id="rc-cross")
            rc_v2 = dict(rc_v1, task="v2")
            p1 = know._day_path(cfg, day1)
            p1.parent.mkdir(parents=True, exist_ok=True)
            with open(p1, "a", encoding="utf-8") as f:
                f.write(json.dumps(rc_v1) + "\n")
            p2 = know._day_path(cfg, day2)
            p2.parent.mkdir(parents=True, exist_ok=True)
            with open(p2, "a", encoding="utf-8") as f:
                f.write(json.dumps(rc_v2) + "\n")
            records, _ = know.read_all(cfg)
            cross = next(r for r in records if r["id"] == "rc-cross")
            self.assertEqual(cross["task"], "v2")  # later day wins

    def test_read_all_days_window(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, _ = make_cfg(t)
            today = datetime.date.today()
            yesterday = today - datetime.timedelta(days=1)
            two_days_ago = today - datetime.timedelta(days=2)
            rc_old = know.routing_card(task="old", id="rc-old")
            rc_new = know.routing_card(task="new", id="rc-new")
            # Write old card to two days ago
            p_old = know._day_path(cfg, two_days_ago)
            p_old.parent.mkdir(parents=True, exist_ok=True)
            with open(p_old, "a", encoding="utf-8") as f:
                f.write(json.dumps(rc_old) + "\n")
            # Write new card to yesterday
            p_new = know._day_path(cfg, yesterday)
            p_new.parent.mkdir(parents=True, exist_ok=True)
            with open(p_new, "a", encoding="utf-8") as f:
                f.write(json.dumps(rc_new) + "\n")
            # days=2 should include yesterday but not two days ago
            records, _ = know.read_all(cfg, days=2)
            ids = {r["id"] for r in records}
            self.assertIn("rc-new", ids)
            self.assertNotIn("rc-old", ids)

    # Fix 7: project command uses all days for linked routing cards
    def test_project_finds_linked_cards_across_days(self):
        with tempfile.TemporaryDirectory() as t:
            cfg, _, p = make_cfg(t)
            rc = know.routing_card(task="step 1", project="kit")
            bc = know.build_card(project="kit", step="added know layer", why="needed it",
                                 files=["know.py"], routing_cards=[rc["id"]])
            know.write(cfg, rc)
            know.write(cfg, bc)
            # Write rc to an older day
            yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
            old_p = know._day_path(cfg, yesterday)
            old_p.parent.mkdir(parents=True, exist_ok=True)
            # Write the rc also to yesterday
            rc2 = dict(rc, task="updated task")
            with open(old_p, "a", encoding="utf-8") as f:
                f.write(json.dumps(rc2) + "\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_code = know_report.main(["--config", p, "project", "kit"])
            self.assertEqual(rc_code, 0)
            out = buf.getvalue()
            self.assertIn(rc["id"], out)


class NewIdTests(unittest.TestCase):
    def test_new_id_format(self):
        rid = know.new_id("rc")
        self.assertTrue(rid.startswith("rc-"))
        parts = rid.split("-")
        self.assertEqual(parts[0], "rc")
        self.assertEqual(len(parts[1]), 8)    # YYYYMMDD
        self.assertEqual(len(parts[2]), 6)    # HHMMSS
        self.assertEqual(len(parts[3]), 4)    # hex

    def test_new_id_unique(self):
        ids = {know.new_id("rc") for _ in range(100)}
        self.assertGreater(len(ids), 95)  # high probability of uniqueness within 100


if __name__ == "__main__":
    unittest.main()