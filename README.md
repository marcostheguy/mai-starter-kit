# MAI starter kit, v0.3.2

**Just cloned this? Open the folder in the Claude desktop app (Code tab) and type `start kit`.** Claude reads the docs in order (why, tutorial, install, play-through) and walks you through them. Nothing else is needed to begin; the rest of this page is the map.

Note: some parts of the kit (the privacy gate's word lists, the examples) were written by a health-care professional, for health-care professionals. If that is not you, skip those parts; nothing else depends on them.

A bare-bones, customizable second brain: about 30% of a full system (the basic processing layer; 60% adds input and output layers, 100% is the polished goal), built to be bent. An Obsidian vault the AI maintains (Karpathy's LLM Wiki pattern), a rulebook it reads on message one, a daily rhythm, and one pipeline for everything you capture.

## What it is
- **A vault template** (`vault-template/`): Raw sources, then Wiki (summaries, concepts, entities, an index and a log the AI keeps), plus your Day-1 files: `NOW`, `AREAS`, a ledger, a daily note template, an inbox, and the morning, night, Sunday and intake prompts.
- **A short rulebook** (`CLAUDE.md`) with blanks that `setup.py` fills from a few questions.
- **Python scripts** (`scripts/`, standard library only, Mac and Windows): the Inbox to Shipped spine (inbox, then a card with a confidence score, then a five-way route: ledger, todoist, calendar, wiki, drop, then one human review page), a people module (CRM), a privacy gate any script can call before text leaves your machine, a backup, folder snapshots, a chat copier (your chats stay on your own computer), a contribute script that sends the maintainer a scrubbed report, a ledger exporter, a usage report, a day packet for cheap routines, a free research feed, a free-model list, a storage check.
- **One settings file**, `config.toml`. Every script takes its paths and names from it.

## What it is not
- Not a copy of anyone's personal setup, and no personal integrations: no importers for messages, photos or voice (optional modules; the switches exist, off by default), no health records. Nothing here handles health-care or other people's private data, and you should not add it.
- Not hosted. Your data stays on your machine; no telemetry; keys stay in your OS or environment, never in files.
- Not self-running by default. The computer must be on. The kit schedules nothing unless you set up a timer or a Claude routine (`docs/TUTORIAL.md`, section 3b).

## Install with a buddy
Friends install one pair at a time. Two people, one computer: one drives and types, the other reads the steps from `docs/INSTALL.md` and watches for skipped lines. Then swap. The pairing table is `docs/BUDDIES.md`.

## Your first hour
1. Install the basics (`docs/INSTALL.md`: Mac or Windows; phones are a section there, not an install). About an hour the first time.
2. `python3 setup.py` (Windows: `py -3 setup.py`): a few questions (5 minutes), then your config and vault exist.
3. Open the vault in Obsidian and in the Claude desktop app (Code tab). Type `start`.
4. Capture into `Inbox/`. Run `python3 scripts/inbox_router.py`, then `python3 scripts/review.py page` (Windows: `py -3 scripts\inbox_router.py`, `py -3 scripts\review.py page`), and answer in chat: `ok 1 3; drop 2; ok rest`.

New here? Read `docs/WHY.md` (one page: why it is built this way), then `docs/TUTORIAL.md`, then walk `docs/PLAY-THROUGH.md`, your guided first day.

Every script has `--help` and `--dry-run`. `python3 tools/cleanroom_test.py` (Windows: `py -3 tools\cleanroom_test.py`) proves a fresh copy works. On Windows, read every `python3` in these docs as `py -3`.

## Map
`config.example.toml` · `setup.py` · `kitlib/` shared code · `scripts/` · `vault-template/` · `docs/` (INSTALL, TUTORIAL, PLAY-THROUGH, TIERS, CONTRIBUTE, FRONT-DOOR, BUDDIES, WHY) · `tools/` (scrub, cleanroom test) · `tests/`

## Rules the kit keeps
Your data stays yours. Keys stay with you. Every send needs your yes. Your words and the AI's are kept apart. Cost is stated before a big run. Nothing you capture is deleted; it moves to a `_processed` or `_dropped` folder.
