# MAI starter kit (overview) · v0.4, experimental

**Just cloned this? Open the folder in the Claude desktop app (Code tab) and type `start kit`.** Claude asks what you want, sets up only those pieces, and walks you through the keys one at a time. Nothing else is needed to begin; the rest of this page is the map.

**Want the one-page version to pass on?** `docs/30-60-100.md`.

## The trade
Every time you use a very powerful tool, you trade your **privacy**, your **agency** and your **understanding** for its capability. The big AI systems are wrappers around chips: you pay to use those chips, and part of what you pay with is those three things. As capability keeps rising and open-source models catch up, those three will be worth far more than the capability you got for them. And even if open source stops getting better, you still have to decide how much of your privacy, agency and understanding you give up.

This kit is a wrapper you own around those systems. You make that decision task by task, and you can see what you gave.

## What it does
1. **Any task, the cheapest way.** The cheapest model that can do the job, given the least information it needs, climbing to a stronger model only when it has to, one step at a time. New models are pulled in as they appear.
2. **As many channels in as you allow.** Typing, voice, messages, apps, your screen, sensors: whatever you choose to let in becomes a continuous feedback loop of useful products, ideas and automations for you.
3. **It knows what it still needs.** For each task it works out what is missing and asks you for exactly that.
4. **You KNOW.** That it had the right and relevant information, that it was used only for the task at hand, and where every piece went.

Honestly: at 30% (v0.4) these four are mostly rules and records, not finished features. `docs/TIERS.md` ("Where the 30% stands today") shows what exists.

**A friend's first read**, after an hour's walk-through (2026-11-30), quoted exactly:
> what youre making: a general use tool for any purpose that contains a workflow that token optimizes anything the user asks it to do with all the available models with the ability to pull in new ones and evolve and adapt, all while working with speech to text interface, that also takes into account all anonymized information about self and habits and behaviours for optimization; this tool having collected all of your data also has the ability to identify what information is needed from you given the task that you give it to eventually provide the best possible output
>
> the innovative point: this tech gives the user to KNOW that its given it the correct and relevant information and also to KNOW that its being used for the task at hand
>
> bonus tech: all data will be intrinsically more safely used with this wrapper than interacting with the LLMs from the companies (eg claude or google
>
> bonus tech 2: the product includes the ability for the user to give it information via hardware/sensory modalities including visual, audio and biometric; with the ability to scrape app data, contacts, chats, beyond what the user just types at it

(The two "bonus" items aren't extras. Safer use is the point of the wrapper (the trade, above), and more channels in is part 2: how it learns what you need.)

**Any piece of this can be rebuilt as needed.** The scripts, the tools, even the folder layout: swap them, rewrite them, replace them. The conceptual framework is what matters: the trade, the four parts above, the four knowledge layers and the know layer below.

## What you get
After your first day (about two hours, most of it installing):
- **One place to drop anything.** A thought, a task, a link: put it in `Inbox/`. The kit sorts it (a dated task, an event, a someday item, something to learn, or noise) and asks you only about the ones it is unsure of.
- **A morning plan and a night wrap-up** from your own notes and lists, when you type `start` or `night`. Every chat picks up where the last one stopped, because the memory lives in your files, not in the chat.
- **A ledger for every area of your life** (health, work, money: whatever areas you name), so the someday things stop living in your head.
- **Your data stays on your computer.** Anything the kit's scripts send to a model passes a privacy check first, and nothing goes to anyone without your typed yes.

What it looks like: three captures in, one review page out. This is real output from the kit (card ids left out):

```text
# Review 2026-11-26
3 waiting · 0 routed automatically today · answer in your Claude chat, e.g. `ok 1 3; to 2 wiki; drop 4; ok rest`

1. calendar (event, conf 0.55): dentist appointment on friday at 3pm
2. todoist (task, conf 0.55): call the bank tomorrow about the card
3. wiki (note, conf 0.30): a podcast about local history
```

You answer in one line (`ok 1 2; to 3 ledger`) and each item goes where it belongs. "conf" is how sure the sorter is: below 0.70 it waits for you. This run used the free offline sorter, which is unsure on purpose; a cloud model is surer and asks less.

## The grounding architecture
Two ideas hold the whole system up. Everything else is built on them.

**1. Four knowledge layers, each answering a different kind of question.** None replaces another. Have one of each; which tool you use for each is up to you.

| Layer | The question it answers | What the maintainer uses | In the kit |
|---|---|---|---|
| Search database | "Find the note that says X" | a local full-text index on his own computer, searched before any model is called | 30%: the assistant searches your vault on your computer first (WHY 5); 60%: a real index |
| Graph memory | "How do these documents connect?" | Cognee (documents into a graph plus meaning search) | 60% |
| Code map | "How does this code fit together, and what breaks if I change X?" | Graphify (code into a one-page map; no model needed) | 60% |
| The wiki | "What do I think, and what's the story?" | Karpathy's LLM Wiki pattern: the assistant keeps it, you curate it | 30% (the vault template) |

Bring your own tool for any layer (another graph memory, another code mapper, another database) if you prefer it. The point is to have something in each layer. (WHY idea 10.)

**2. The know layer: you know where your data went, and that it was enough.** Every model call the kit makes leaves a **routing card**: what kind of data it was, whose it was, where it went, which model saw it and what it cost. It never stores the words themselves. Every task can have a **receipt** that joins its cards, and every build step a **build card**. (WHY idea 8.)
- **Experimental (v0.4):** built and tested, but the fields and commands may still change. It ships now because it is the most important part of the system.
- Try `python3 scripts/know_report.py day` (Tutorial section 7b).
- Routing by kind of data starts in **log-only** mode: each card shows what the route table *would* have held or moved, and nothing is blocked beyond the privacy gate. Switch it on with `[know] enforce = true` in `config.toml`.

**Already have a vault?** That works too. Setup adds only what is missing and never changes, moves or overwrites your notes: see "Already have a vault?" in `docs/INSTALL.md`.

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
2. `python3 setup.py` (Windows: `py -3 setup.py`): a few questions (5 minutes), then your config and vault exist (a new folder, or your existing vault with only the missing pieces added).
3. Open the vault in Obsidian and in the Claude desktop app (Code tab). Type `start`.
4. Capture into `Inbox/`. Run `python3 scripts/inbox_router.py`, then `python3 scripts/review.py page` (Windows: `py -3 scripts\inbox_router.py`, `py -3 scripts\review.py page`), and answer in chat: `ok 1 3; drop 2; ok rest`.

New here? Read `docs/WHY.md` (one page: why it is built this way), then `docs/TUTORIAL.md`, then walk `docs/PLAY-THROUGH.md`, your guided first day.

Every script has `--help` and `--dry-run`. `python3 tools/cleanroom_test.py` (Windows: `py -3 tools\cleanroom_test.py`) proves a fresh copy works. On Windows, read every `python3` in these docs as `py -3`.

## Contribute is the usage policy
`scripts/contribute.py` is how the group shares the work. After your first week, and then weekly or after any change worth sharing, you run it: it writes a scrubbed report (your three answers, counts and file names, never your notes) and sends nothing until you do. The maintainer runs what you send in a sandbox, tests it, and merges whatever is useful for everyone into the next build. So the group crowdsources the building, and by proxy the token cost: one person's fix is everyone's fix. See `docs/CONTRIBUTE.md`.

## Map
`config.example.toml` · `setup.py` · `kitlib/` shared code · `scripts/` · `vault-template/` · `docs/` (30-60-100, INSTALL, TUTORIAL, PLAY-THROUGH, TIERS, CONTRIBUTE, FRONT-DOOR, BUDDIES, WHY) · `tools/` (scrub, cleanroom test) · `tests/`

## Rules the kit keeps
Your data stays yours. Keys stay with you. Every send needs your yes. Your words and the AI's are kept apart. Cost is stated before a big run, and a build above a set size asks first (Tutorial section 9). Nothing you capture is deleted; it moves to a `_processed` or `_dropped` folder.
