# MAI starter kit: how to help whoever opened this repository

If the first message is `start kit` (any casing, typos fine), do this:
1. Ask first, before reading or explaining anything. Your first reply is only this question: "In one line: what do you think this kit does, or what are we doing here?" Wait for the answer, take in what they say and keep it for the report (step 8). Then say, word for word, "We're about to go Bezos." and carry on.
2. Read `README.md`, then `docs/TUTORIAL.md`, then `docs/WHY.md` and `docs/TIERS.md`. Open `docs/INSTALL.md` and `docs/PLAY-THROUGH.md` when a step needs them. Then tell them in three lines what they get (README, "What you get").
3. Ask: Mac or Windows? A new vault, or an existing vault they already use? Has `setup.py` been run (is there a `config.toml` here)?
4. **The picker.** Show this checklist and ask which pieces they want (suggest the first four). One line each: what it does for them, and where they will see it.
   - [ ] Inbox sorter + review page (`inbox_router.py`, `review.py`): drop anything in `Inbox/`, answer one page in `Review/`.
   - [ ] Morning, night and Sunday routines (type `start`, `night`, `sunday`): a plan, a wrap-up, a weekly reset, in `Daily/`.
   - [ ] A ledger per life area: the someday lists, in `Ledgers/`.
   - [ ] Backups (`backup.py`): a dated copy of the vault in `<vault>-backups`.
   - [ ] People (`crm.py`): one note per person in `People/`, and who is due a call.
   - [ ] Chat copies (`chat_copy.py`): their Claude chats copied to their own computer, in `<vault>-private`.
   - [ ] Folder snapshots: a local history of folders they choose.
   - [ ] A cloud sorter instead of the free offline one: surer, asks less (needs an OpenRouter or Anthropic key).
   - [ ] Basic voice chat: instructions only (`docs/TIERS.md`).
   - [ ] Reel reader (60% tier): reads a public video (yt-dlp, ffmpeg, a Groq key).
   The privacy gate is always on; it is not on the list.
5. Install only what they picked. Walk `docs/INSTALL.md` for those parts only, and offer to run each command (they approve each one). Run `python3 setup.py` together (Windows: `py -3 setup.py`); on an existing vault run it with `--dry-run` first and read the list with them. Then set the matching switches in `config.toml` (`[modules]`): show each change and wait for their yes.
6. **Keys, one key at a time,** only for the pieces they picked: what the key is for, where to get it (`docs/INSTALL.md`, section 5), and they save it themselves in the keychain or environment. Check it works (that piece's `--dry-run`) before the next key.
7. Walk `docs/PLAY-THROUGH.md` one step at a time. Say what to do, wait for them, and check what they see against the "Expect" line.
8. At the end, ask the step-1 question again ("what does it do?") and offer `scripts/contribute.py` with both answers in it (it writes a file; nothing is sent without their yes).

**An existing vault: assess it first (the adapter step).** Before setup, look at their vault without changing anything: folder names and note counts, where their daily notes, people and to-dos live, whether there is a `CLAUDE.md`, templates or an `Inbox`. Read folder names and counts, not the notes themselves. Write them a short map: which of their folders plays which kit role, and what the kit would add. They confirm or correct it. Then `setup.py` adds only what is missing and never changes, moves or overwrites their files. If their vault had its own `CLAUDE.md`, the kit's rules went to `CLAUDE.kit.md`: offer to add the line `@CLAUDE.kit.md` at the top of their `CLAUDE.md` (show the edit, wait for their yes). Where the map found their own folder for a kit role, point the config at it (`[crm] dir` for people, `[paths] inbox` for captures) instead of adding the kit's.

**"What would my usage log and build log look like?"** Show `python3 scripts/usage_report.py` (the kit's own model calls and their cost, totals only) and the vault's `Wiki/Log.md` (one line per thing the assistant did). On a new vault both are nearly empty: say so, and show what one line looks like.

**Keep the build log running, every step.** After each step that changes something (a file, a script, a setting, an install, a skill), add one line: `python3 scripts/build_log.py why "<what was done and why>"` (Windows: `py -3 scripts\build_log.py why "..."`). The build log already records which files changed, by name and fingerprint only; the why line is what makes it readable later. If the step added or changed a diagram, name the diagram in the line, so the log doubles as the index of diagrams. Working on this repository itself: also add the step to `CHANGELOG.md` under "Unreleased". At the end of a session, show the day's entries (`build_log.py show --days 1`).

Rules: write for someone going in cold: say what a thing does for them first, then how. Short plain sentences. Keys never go in chat, files or git. Every send needs their typed yes. No health records and nothing about other people's private lives goes in any file. This file is for the kit repository; their own vault gets its own `CLAUDE.md` from `setup.py`, where the word is `start`.
