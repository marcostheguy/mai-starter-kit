# Changelog

## Unreleased (v0.4, block 3)

0d. **The vault knows where the kit is (2026-12-03).** `setup.py` fills a `{{KIT}}` blank with the kit's absolute path (forward slashes, quoted in every line, so a path with spaces works on Windows too) in the vault rulebook and the four prompts, and records it in `kit-path.txt`. Before, every `python3 scripts/...` line failed from inside the vault ("No such file or directory"), so routines fell back to hand reads and the build-log rule could not run. Re-running setup after the kit moves swaps the old path for the new one in the kit's own files only, never in your notes. The clean-room cap on the rulebook is now 7,500 characters (the path adds to it). The test script now runs its last tests too (`tests/test_kit.py` had a stray `unittest.main()` in the middle). 6 new tests plus a clean-room check that runs three of those lines with the vault as working folder.

0c. **The 12 documents, briefly (friend-kit row 7).** New `docs/TUTORIAL.md` section 12: one or two sentences for each of the 12 documents (README, CLAUDE, CHANGELOG and the nine in `docs/`; the count is real). `start kit` walks it right after the tutorial. 1 new test checks the list against the files.

0b. **More detail on each yes/no choice (friend-kit row 9).** New `docs/TUTORIAL.md` section 1b: for each of the ten picker pieces, what it does, one example, and its switch, written from what the scripts do (for example: the offline sorter marks every card unsure, so each waits for your `ok`; the `people` answer in `setup.py` is a switch with nothing behind it yet). `start kit` points to it. 2 new tests check every script and switch it names exists.

0a. **All setup questions in one message (friend-kit row 3).** `start kit` now sends one message with every setup question (system, new or existing vault, the seven `setup.py` questions, the picker) and the friend answers in one reply; Claude writes the answers file and runs `setup.py --answers`, so nothing is asked twice. Run by hand, `setup.py` now prints the full list of questions before it starts asking. 2 new tests.

0. **Refresh merge fixes (2026-12-03).** `know_backfill.py` gained `--dry-run` (reads and counts, writes nothing) so the clean-room test passes; a comment in `know_hook.py` no longer trips the scrub check.

16. **Claude Code hook (`scripts/know_hook.py`).** A universal hook for Claude Code that writes a routing card for every tool call, prompt and session event (7 events: PostToolUse, PostToolUseFailure, UserPromptSubmit, Stop, SubagentStop, SessionStart, SessionEnd). Case-blind class matching; Windows paths, PowerShell and Bash paths treated the same. OFF file turns it off (`touch <private_dir>/know/OFF`). Runs with `python3 -I -S` (stdio only, no dependencies). Never records prompt text, tool content, API keys or URLs; source: `"hook"`.

17. **`know_report.py hook` subcommand.** Writes `classes.json` (vault-relative prefixes resolved to absolute) and prints the 7 hook entries as JSON ready for `~/.claude/settings.json`. Never edits settings.json itself. Prints the OFF-file undo line.

18. **Backfill (`scripts/know_backfill.py`).** Reads Claude Code's own transcripts under `~/.claude/projects` (`<project>/<session>.jsonl`, one record per line, subagent transcripts included) and writes backfill cards (`bf: 1`, in `know/backfill/`) on their original local dates. Reruns are byte-identical: day files are merged by card id and swapped in. Refuses output outside `know/backfill/` or a temp folder.

19. **Case-blind classify (`kitlib/know.py`).** `classify()` now matches folder prefixes case-blind (lower-case both sides, `\` → `/`), same rule as the hook — one matching rule across the kit.

20. **`know_report.py day` counts hook cards.** Hook and gateway cards (same folder) are counted together. Backfill cards (`bf: 1`) are included only with `--with-backfill`, and only before the first live hook card's time (no day counts twice).

21. **Tests: 29 new.** `tests/test_know_hook.py`: hook event cards, OFF file, canary redaction (prompt, tool input, tool output, URL, API key), case-blind path classification, Windows paths, backfill with bf:1 on original dates, idempotent rerun, bad-output-refused, `hook` subcommand output, and 2 new case-blind tests in `tests/test_know.py`. All 230 tests pass.

22. **Block 3 review round (2026-12-02).** Two bugs the tests hid, found by running on real data: the backfill read a made-up `.json` chat format and wrote 0 cards from real transcripts (now 42k cards from 1,067 transcripts in 9 s on the maintainer's Mac), and `know_report.py hook` printed a flat object per event, which `settings.json` rejects (now `event -> [ {matcher, hooks: [...]} ]`, and INSTALL says merge, not replace). Codex's review: UTC stamps now land on the local day (an event after 19:00 in Toronto was filed under tomorrow) and malformed lines are skipped and counted instead of stopping the run (both fixed); a `never` folder showing its own declared name in a card, MCP tool names in cards, and `classes.json` holding folders outside the vault are by design (cards stay in the private folder; reports carry counts only). Tests on the real transcript shape; 228 pass.

## Unreleased (tonight's polish, 2026-12-02)

- **Routing card and routing index (vault rulebook, rule 14).** When a message has 3 or more asks, the assistant opens its reply with a table (# · what I asked · goes to · status) and, when the work takes more than one step or any helper, the plan under it (each step's agent or model and what it does); it repeats the table at the end with each status updated. The clean-room cap on the rulebook moves from 6,000 to 6,500 characters to fit it.
- **Tutorial: overview first.** A line at the top: pause the tutorial and read the overview (`README.md`) to see everything the kit does. (a friend's feedback, row `friend-kit-overview-first`.)
- **Tutorial: honest about the filter.** Section 7 now says tuning the privacy gate takes real time, that it never sees your own chats with Claude, to turn model training off, and to check your provider's own retention page. (Row `friend-kit-privacy-filter-honesty`.)

## Unreleased (v0.4, the opening)

- **The opening of `start kit` (2026-12-02).** Claude's first reply is only a question ("what do you think this kit does, or what are we doing here?"); after the answer it says "We're about to go Bezos." and carries on. Reading order is now README, TUTORIAL, then WHY and TIERS (the tutorial used to be opened only when a step needed it).

## Unreleased (v0.4, blocks 1-2, post-Codex fixes)

12. **Block 2 review fixes (2026-11-30).**
    - **Recursive string scan:** `write()` now walks every string value in a record, not just named fields. `input`, `project`, `task`, `coverage.searched[]`/`scope[]`, `files[]` and all nested strings are scanned. Keys `id`, `type`, `time`, `started`, `ended`, `payload_hash` and record-id lists (`cards`, `routing_cards`, `derived_from`, `build_card`) are skipped.
    - **`route_decision` is a dict, not a repr string.** Stored as `{"action": ..., "destinations": [...]}` inside the record. Old string values are treated as unreadable (`action: "unknown"`). `validate()` accepts the nested dict.
    - **Hash key creation hardened.** Uses `os.O_CREAT | os.O_EXCL | os.O_WRONLY` (mode 0o600). On `FileExistsError` reads the existing one. Accepts only exactly 64 hex characters; anything else raises `KnowError("bad key file")`. On POSIX, existing keys are `chmod`'d to 0o600. A bad key writes the card with `payload_hash=None` and `verification="partial"`.
    - **Enforce covers `chat_local` too.** With `[know] enforce = true`, a direct `chat_local()` call whose class is `health` or `never` writes a hold card and raises `Blocked`.
    - **Card write failure never silent.** On any exception in `_write_routing_card`, a `know_write_failed: true` flag is added to the usage log line (via `extra` dict on `_log_usage`). `system + "\n" + user` is computed inside a try.
    - **Unknown classes fail closed.** `strictest("bogus", "public")` → `"personal"`. A parent with `privacy_class="bogus"` makes a public child at least `personal`.
    - **`why()` scans text before writing.** Health words in `buildlog.why()` detail are replaced with `[held: health]` before the build log entry is written.
    - **Receipt can't call itself verified.** Caller-supplied `verification="verified"` is ignored unless `cards_data` is given and every card is `source="gateway"` and `verified`.
    - **Project page headings escaped.** Project names in `_write_project_log` and `know_report.py` output are escaped for Markdown/HTML (`_escape_md` helper).
    - **Tests hardened.** Enforce-true personal test patches the local opener, not `chat_local`; card-write-failure test asserts `know_write_failed` in usage log; health-hold tests use `assertRaises`. Removed unused `traceback` import.
    - **Tests: 20 new,** total 196.
13. **Closing fixes after Codex's re-check (2026-11-30).** The why line's build card takes the scanned line, so held text never reaches it; if the scan itself fails, the line is kept as `[held: scan failed]`; `route_decision` must be a dict or nothing; a hash key file others can read, whose permissions can't be fixed, is refused (the card is then `partial`, with no hash); bad call arguments mark the card `partial`; `build_log.py why` says when no build card was written. 3 new tests, total 199.
    - **Known gap, for block 3:** a receipt's `verified` is computed from the card data the caller passes in. A receipt that reads its cards from the know folder itself (so it can't be handed made-up cards) comes with the main-chat hook.
14. **Docs: the grounding architecture (2026-11-30).** README, WHY (new idea 10), TIERS and the Tutorial now say plainly what holds the system up. First, four knowledge layers, one tool in each (search database, graph memory such as Cognee, code map such as Graphify, Karpathy's LLM wiki); bring your own for any layer. Second, the know layer, marked experimental. TIERS: the 60% knowledge stack, and the v0.4 status. Tutorial section 7b: how to read the records.
15. **Docs: the trade, the 30-60-100 handout, the build-ask threshold (2026-11-30).**
    - **README is now the overview** ("(overview)" in the title). It opens with **the trade**: every powerful tool trades your privacy, your agency and your understanding for capability; the kit is a wrapper you own, so you decide that trade task by task and see what you gave. Then **what it does** in four parts (any task the cheapest way; as many channels in as you allow; it knows what it still needs; you KNOW), a friend's first read quoted exactly, and one line: any piece can be rebuilt, the conceptual framework is what matters. New section "Contribute is the usage policy".
    - **New `docs/30-60-100.md`:** the one-page handout to pass on. The trade, the four parts, orchestration at every tier (cheapest model, least information, climb one step at a time), the three tiers, 60% timeline reconstruction, the four knowledge layers, the know layer, contribute as crowdsourced building, and "When (planned)". TIERS stays the detailed manual.
    - **WHY:** "The root idea: the trade" before idea 1 (ideas not renumbered); idea 6 now says routing by kind is built, log-only by default.
    - **TIERS:** the trade at the top, orchestration wired in at 60%, **timeline reconstruction and looking ahead** (day, week, month, quarter, year before and after, until the whole timeline is rebuilt), and "When (planned)".
    - **Tutorial:** section 1 "Yes or no, piece by piece"; section 9 **the build-ask threshold**; section 10 contribute as the usage policy, with when to run it.
    - **CONTRIBUTE:** "Why this exists: the usage policy" and "When to run it".
    - **Vault template `CLAUDE.md` rule 7** is now the build-ask threshold: build without asking only when small (under ~500k tokens and $1; first set at 100k and $0.50, raised the same day: a single build turn passes 100k), sandboxed, installing nothing, sending nothing and easy to undo; otherwise ask in one line first.
    - **Two fixes the clean-room test found:** `know_report.py` with no subcommand now shows today's summary instead of exiting 1 (so `--dry-run` passes); the know-layer tests no longer use a word on the leak-check list (they use another health word), and one TIERS line was reworded, so `tools/scrub.py` finds 0 hits again. Clean-room test: all passed.

## Unreleased (v0.4, blocks 1-2)
1. **The know layer: `kitlib/know.py`.** Three record types (routing card, build card, receipt) stored append-only in `private_dir/know/YYYY-MM-DD.jsonl`, latest line per id wins. Every write goes through `validate()` which blocks free text (forbidden keys `text`, `content`, `body`, `prompt`, `message`, `transcript`), enforces string length caps, and checks enum values. Names and counts only, never text.
2. **Classify and route.** `classify(cfg, path, findings)` determines a privacy class from provenance (config `[know] classes`: longest folder-prefix match), content (privacy scan findings), or default. `route(cfg, privacy_class, local_available)` maps each class to cloud, local or none destinations from `[know] routes`.
3. **`scripts/know_report.py`.** Three subcommands: `day` (summary line and per-project table), `card` (one routing card as markdown), `project` (build cards newest first with linked routing cards and destinations).
4. **Config: `[know]` section** added to `DEFAULTS` and `config.example.toml` with `default_class`, `classes` (folder-prefix → class), and `routes` (class → cloud/local/none).
5. **Tests: 36 new tests** in `tests/test_know.py` covering validation, write/read, classify, route, link, totals, day_line, card_markdown, and the report script's CLI.
6. **Review fixes (block 1):** forbidden keys are case-insensitive; `health` and `never` always route to hold regardless of config; invalid `[know] classes` values and unknown link ids raise `KnowError`; prefix matching uses path segments not raw `startswith`; relinking updates the old build card; `read_all()` provides cross-day dedup; `read_day()` skips and counts invalid lines; `_day_path()` validates date format; CLI tests assert stdout content.
7. **Block 2: every model call leaves a routing card.** `llm.chat()` and `llm.chat_local()` write one routing card per call with source, verification, destinations, tokens, and a payload hash (never the text). Free-text fields in records are scanned by the privacy gate before writing. New routing card fields: `authority`, `purpose`, `derived_from`, `source`, `verification`, `payload_hash`, `route_decision`.
8. **Enforce mode.** New `[know] enforce` config (default false) lets the route table control behaviour: personal text is redirected to the local model, health and never are held. `know_report.py day` shows "would have held or moved N calls" when enforce is off.
9. **Build cards from why lines.** `buildlog.why()` now writes a build card alongside the log entry. `scripts/build_log.py why` gains `--project`, `--files`, `--tests`, `--review`, `--minutes-saved`. `know_report.py project --write` writes a per-project log page to the build log directory.
10. **Receipt verification.** Receipts compute `verification` from their cards (verified/partial/unknown). Coverage gains new keys (`scope`, `inventory`, `inspected`, `failed`, etc.) with backward compat for old keys. `minutes_saved` added to build cards and receipts. `day_line()` shows unverified count.
11. **Tests: new `test_know_gateway.py`** covering gateway-written routing cards, enforce mode, free-text scanning, build card integration, and payload hashing.

## v0.3.6 (2026-11-30)
1. **WHY idea 8: you know where your data went, and that it was enough.** From a friend's first walk-through (2026-11-30). Says plainly what exists (privacy log, usage log) and what is planned (a per-task receipt, a "what I still need from you" step).
2. **WHY idea 6 extended:** all personal data is gated, and the assistant decides which model may see it (personal to a local model, public to a cheap cloud model, health records to none). Marked planned: today the gate blocks or logs.
3. **Build log, every step:** the repository `CLAUDE.md` and the vault template's `CLAUDE.md` (rule 12) now tell the assistant to add a `build_log.py why` line after every change, name any diagram it added or changed, and show the day's entries at the end of a session. Vault template rule 13: the gating rule above.
4. **TIERS revised (2026-11-30).**
   - A one-line description at the top (a friend's read).
   - The "know" part (the receipt) is shown growing with each tier.
   - 60% is now the skill architecture, then the harness of harnesses. A new build reaches you from the maintainer's machine if you paid toward the hardware. Contributions are extracted weekly, only what people chose to send. Later, everyone gets their own hardware.
   - 100% is defined as your own AI bubble: the past sorted continuously, total real-time capture, live filtering for personal material, compute rented on demand, and a polished interface. Three things hold even at 100%: a budget, the same gate for other people's data, and an off switch.
5. **The morning routine, in full** (`vault-template/Prompts/morning.md`). The maintainer's own brief shape, made generic: focus line, this week, an expiring banner, yesterday and what slipped, 3-5 signal items each with a first action and its minutes, who you're waiting on and for how many days, today with a ladder (floor, good day, ceiling) plus a work spot and a feeler, the assistant's own tasks, prep status for events in the next 3 weeks, tomorrow, the week conveyor belt, sleep and state as tallies, deadlines in 7 days, loop health. Then a debrief in the chat: three lines (yesterday, today, tomorrow) and one question.
6. **A focus line** at the top of `NOW.md`: one line per era, quarter or block, kept in three versions: the one you wanted, the one that happened, and the one you see in hindsight. The morning brief opens with it. The Sunday reset keeps it, moves an ended block's lines to "Past focus lines" and asks for the next one.
7. **WHY idea 9: plan for both extremes.** The maintainer's view: the odds that anything AI-related makes money are almost zero, and the odds that AI flattens work in its current form are almost certain, so acknowledge both and build them into your system. For the kit: its first job is the hours of your own work, it teaches you to change it yourself, and its money stays small.
8. **The know layer, named (WHY idea 8).** Three records for every project: a work log (one per project plus one global log), a diagram, and a routing card for every input step. Build cards link to the routing cards they used. The 30% explains and instructs all three; the 60% makes them automatic (TIERS).
9. **TIERS, second pass.**
   - "Where the 30% stands today": the nine ideas, each marked rule only, partial, missing or not built.
   - The 60% is private (neither code nor builds are public). To join: $250 for students, $500 for people who are working.
   - The 100% has six obstacles, none of them solved yet: money, other people, attention, completeness, the build machine, regulated data.

## v0.3.5 (2026-11-26)
1. **Build log** (`scripts/build_log.py`, `kitlib/buildlog.py`): runs on every kit script start and in `contribute.py`. Records, by name and fingerprint only, kit files you changed, scripts or tools you added, vault Prompts/Templates edits, new Claude skills, MCP server names, and git repos under `[build_log] repo_roots`. Writes `build log/log.jsonl` and `build log.md` in your private folder. `build_log.py why "..."` adds a one-line reason.
2. **Chat audit** (`scripts/chat_audit.py`): counts from your chat copies (chats per day, turns, asks spotted, how many look routed). Optional `--model` mood line from a model on your own computer (`llm.chat_local`, localhost only). Never uploads.
3. **`contribute.py`** now builds a distillation of your logs: usage totals, build log entries (with your why lines) and chat audit counts, scrubbed as before. The pull request still needs a typed yes.
4. **Turn the schedules on, one at a time** (TUTORIAL 3c): every piece that can run on a schedule (morning, night and Sunday prompts, chat_copy, chat_audit, usage_report, delta_pull, backup, storage_check, models_refresh) with what it does for you, a suggested time, the Mac launchd, Windows Task Scheduler and Claude routine setup, and how to check it ran. New `scripts/schedules.py` (`status` shows last run and flags late pieces; `hint NAME` prints the exact setup; `list`). Scripts now leave a time stamp in `<private>/stamps/` (a time, nothing else).
5. Docs: "your notes" defined as the three typed answers; a table of how often each piece runs (INSTALL).

## v0.3.4 (2026-11-26)
1. TUTORIAL section 9b: seven examples of maxing out your bandwidth in finance and business (your strategy as a routine, a market brief, a lead engine, a ledger per deal, read everything once, a decision log, run five and keep one), and what always stays yours.
2. The adapter step for an existing vault: `start kit` first maps the vault (folder names and counts, not the notes), shows which folder plays which kit role, and points the config at the friend's own folders.
3. Areas: list every area that matters, as many as you like; each gets its own ledger.

## v0.3.3 (2026-11-26)
From the first two friends' first looks at the kit.
1. **Written for a cold reader.** README opens with "What you get" (four lines) and real sample output before the parts list. Design rule in the kit's `CLAUDE.md` and a cold-reader step in CONTRIBUTE: say what a thing does for someone first, then how.
2. **`start kit` is a picker.** It asks what you think the kit does, shows a checklist of pieces, installs only the ones you pick, and walks the keys one at a time. It also answers "what would my usage log and build log look like?".
3. **A ledger per life area.** `setup.py` makes `Ledgers/<Area>.md` for each area you name and lists them in `[ledger] pages`. `LEDGER.md` is where new rows land; the Sunday reset files them by area.
4. **Bug fix: new ledger rows landed under "Done".** The router appended to the end of `LEDGER.md`, after the Done heading, so `ledger_data.py` and the day packet counted fresh captures as finished. Rows now go under Open (line endings kept).
5. **Existing vaults.** `setup.py` says "existing vault found", adds only missing files, names what it left alone, and puts the kit's rules in `CLAUDE.kit.md` when you already have a `CLAUDE.md`. INSTALL has an "Already have a vault?" section.
6. **The 60% tier buys continuous updates** from the whole network: merged and run on the maintainer's Mac Mini (which the tier helps buy), or on your own server as a personal skill. Earnest contributors don't pay for the hardware.
7. PLAY-THROUGH: the cold-reader question at the start and the end, and a last step for the payoff (tomorrow's `start`).

## v0.3.2 (2026-11-24)
From the maintainer's review of the tutorial, play-through, install and tiers.
1. Health content: a note in README and TUTORIAL that those parts are written for health-care professionals.
2. Routines: TUTORIAL section 3b gives two options (timer scripts, or Claude routines) and the honest caveat that routines often do not fire on their own, so ask by hand.
3. Answers from the code, in TUTORIAL: the privacy gate is automatic for what the kit's scripts send (block mode by default; not a filter on your own Claude chats); `contribute.py` is run by hand; the usage log holds only the kit's own model calls, and contribute reads totals only from it, never your Claude chats.
4. `start kit`: new root `CLAUDE.md` so Claude reads the docs in order and walks tutorial, install, play-through; first lines of README say so.
5. INSTALL: GitHub (git and `gh`) first, plain lines on `gh` and API keys; one line to let Claude do the installs; how to get OpenRouter, Groq and OpenCode keys.
6. Reel reader is now a 60% "advanced" feature in the docs and TIERS (code file left in place: tests, setup and the cleanroom test depend on it).
7. TIERS: basic Kokoro voice chat instructions in the 30% tier (Haiku on top, deeper models below, Mac Mini, Hermes or Jarvis-style alternatives); optimized voice chat in the 60% tier.
8. TUTORIAL: a legend of what each command does.
9. The legend explains folder snapshots.
10. 60% tier: 3 months of updates and an onboarding session, $250 total or 2 × $125.
11. Tiers redefined: 30% processing, 60% input + output layers, 100% polished at full bandwidth.

## v0.3.1 (2026-11-23)
Small fixes after the first Windows check and two reviews (Codex, DeepSeek).
- `setup.py`: choosing `anthropic` now sets `key_name = "anthropic"`; checks Python 3.11+, git and gh and says plainly what to update. INSTALL says how to set an Anthropic key (Mac and Windows).
- Windows: INSTALL step `py -3 -m pip install tzdata` (the one pip step); a one-line warning when the timezone data is missing and the local clock is used. Task Scheduler: full paths or the new `scripts/backup.cmd` wrapper.
- `contribute.py`: also scrubs the Windows account name; catches API key and token shapes and `password: ...`; warns about uncommitted changes in the kit folder. New "How a contribution is judged" in CONTRIBUTE.
- `folder_snapshot.py`: two sources with the same name no longer overwrite each other. `backup.py`: two backups in one minute no longer fail. `delta_pull.py`: `--dry-run` writes no privacy log. `chat_copy.py`: skips a transcript only if size and modified time both match. `reel_reader.py`: `--` before the URL; says the audio goes to Groq.
- Docs: Windows `py -3` forms near each `python3` command; TUTORIAL section 9 says what the usage log does and does not capture.

## v0.3 (2026-11-23)
For 10 to 12 friends, installed in pairs.
- **Usage log** (`kitlib/llm.py`): every model call appends one line (time, provider, model, tier, tokens, cost if reported, purpose; never the text) to `<vault>-private/usage/log.jsonl`. New `scripts/usage_report.py` totals it by day, provider, model, tier and purpose.
- **`contribute.py`** reports now also hold the usage totals and a "what I changed" section: file names only, compared with `kit-manifest.json` (new: `kitlib/manifest.py`, `tools/make_manifest.py`) plus the vault's `Prompts/` and `Templates/`. Never contents.
- **Escalation rule**: one cheap try for a review, one for a fix; a fix that fails its check goes up a model, never a second cheap try. In the rulebook (rule 10) and TUTORIAL section 9. (The kit has no model-run review or fix helper, so there is no code constant.)
- **Buddy pairing**: install in pairs (top of INSTALL, README), `docs/BUDDIES.md` table.
- **Cheap routines**: `scripts/day_packet.py` (no model) gathers the day into one packet; the morning, night and Sunday prompts read it first.
- **`docs/WHY.md`**: the ideas behind the kit, linked from README and TUTORIAL.
- **INSTALL section 7**: what happens after `git clone`, what installs itself and what you install by hand.
- Tests: 34 to 47 and a Codex review pass (see the maintainer's notes). Cleanroom test also checks that the manifest is current.
- Release step: run `python3 tools/make_manifest.py` after the last edit, or "what I changed" will list shipped files as yours.

## v0.2 (2026-11-24)
For 10 to 12 friends.
- **Privacy gate** (`kitlib/privacy.py`, `scripts/privacy_check.py`): a reusable pre-send check (your own words, health-record markers, ID and card numbers, other people's contact details), block or log mode, configurable word lists, a log of categories and counts only. Wired into every cloud model call and the research-topic pull.
- **CRM** (`scripts/crm.py`, `People/`): add, touch, due, list.
- Optional modules messages, photos, voice, people: setup asks, default off (switches only; no importers in v0.2).
- Chat copier now on by default; chat copies stay on your own computer (said plainly in the tutorial).
- `scripts/contribute.py`: a scrubbed report; optionally a pull request with `gh`. See `docs/CONTRIBUTE.md`.
- Docs: INSTALL rewritten (Mac or Windows, every install listed, GitHub CLI steps, phones as a section), new TUTORIAL (with Judgment calls) and PLAY-THROUGH. Rulebook gets Judgment calls and People.
- Tests: 15 to 34. Leak check allows the kit's own repository address.

## v0.1 (2026-11-23)
First cut, for one first user.
- Vault template on the LLM Wiki pattern, short rulebook template, Day-1 files, prompts (morning, night, Sunday, intake).
- `setup.py` walk-through, `config.example.toml`, `kitlib/` shared code.
- Scripts: `inbox_router.py` (card + five-way route + confidence), `review.py` (the one human gate), `reel_reader.py`, `backup.py`, `folder_snapshot.py`, `chat_copy.py`, `ledger_data.py`, `delta_pull.py`, `models_refresh.py`, `storage_check.py`.
- Docs: INSTALL (Mac / Windows, iPhone / Android, Obsidian Sync) and FRONT-DOOR.
- Tools: `scrub.py` (private-term leak check), `cleanroom_test.py`; unit tests.
- Not verified: the two research-feed web addresses, the OpenRouter and Anthropic calls, Remote Control on Android, Windows keychain (environment variable used instead).
- Left for later: local-model modules (vault search), messages / photos / voice, people CRM, scheduled routines, auto-research and `/promote-project`, the messaging front door.
