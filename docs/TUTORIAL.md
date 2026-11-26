# Tutorial: how the kit works, front to back

Read this once, then do the guided first day in `PLAY-THROUGH.md`. About 15 minutes. (Or open this folder in the Claude desktop app and type `start kit`: Claude walks you through the docs.)

**A note on health content.** The kit's author works in health care, so some parts (the privacy gate's health-record markers, the rule about no health records in the vault, the judgment-calls section) are written for health-care professionals. If you are not one, you can skim them. The rest of the kit does not depend on them.

## 1. What you are building
A folder of notes (an Obsidian **vault**) that an AI assistant (Claude, in the desktop app) helps you keep. You write and decide. The assistant sorts, summarizes, links and keeps the books. It follows one rulebook, `CLAUDE.md`, in the vault. It reads it at the start of every chat, so you never re-explain yourself.

The ideas behind this design are on one page in `WHY.md`; read it first if you like to know why before how.

Words you will meet:
- **Vault**: the folder Obsidian and the assistant both open.
- **Inbox**: where you drop any capture (a thought, a task, a link). You never sort by hand.
- **Card**: one small record per capture: what it is, where it should go, the next action, and a confidence score.
- **Route**: where a card goes: `ledger` (someday), `todoist` (a task with a date), `calendar` (a time-bound event), `wiki` (something to learn), `drop` (noise).
- **Ledgers**: the someday lists. One per life area in `Ledgers/`, plus `LEDGER.md`, where new rows land until the Sunday reset files them by area.
- **Review page**: the one place the kit asks you anything: low-confidence cards wait there for your yes.
- **Wiki**: notes the assistant writes and keeps (summaries, concepts, people and things), with an Index and a Log.
- **Private folder** (`<vault>-private`): next to the vault, not in it: cards, chat copies, logs. Never synced.

## 2. The three layers (never mixed)
1. **Raw**: sources you save (articles, transcripts). Read-only.
2. **Wiki**: the assistant's. It writes summaries and concept pages from Raw and from your notes.
3. **Your voice**: your daily notes and anything you wrote. The assistant never rewrites your words. Its comments go in a separate note or a `> [!ai]` block. Every note says who wrote it: `origin: self` (you), `origin: ai`, or `ai+self`.

## 3. The day
You open the Claude desktop app (Code tab) on the vault folder and say one word:
- `start`: morning. Yesterday, today's plan, what is coming, one question.
- `inbox`: sort what you captured.
- `night`: close the day.
- `sunday`: the weekly review.
One new chat a day. The prompts behind these words are in `Prompts/`: they are yours to edit.
**Do you have to say the words?** Yes, by default. Nothing starts by itself: you type `start`, `inbox`, `night` or `sunday` (the assistant may also pick one up from context, such as "let's sort my inbox", but do not count on it). Section 3b shows how to make them run on their own.
**Cheap routines: the packet.** Before each routine, the prompt has the assistant run `scripts/day_packet.py` (morning, night or sunday). It is a small script with no model in it: it gathers today's daily note, `NOW.md`, the open ledger rows, the Inbox file names, who is due in your People folder and the cards waiting for review into one file in your private folder, and the assistant reads that one file instead of opening each note. It costs nothing to run and saves the assistant many file reads. You can run it yourself and read it: `python3 scripts/day_packet.py morning --dry-run` (Windows: `py -3 scripts\day_packet.py morning --dry-run`; read every `python3` in this tutorial as `py -3` there).

## 3b. Routines on their own: two options
Both are optional. Pick one, or neither.
- **Option A: timer scripts.** A scheduled job on your computer runs a script at a set time: launchd (or cron) on a Mac, Task Scheduler on Windows (see `INSTALL.md`, section 6). Good for the no-model scripts: `day_packet.py`, `backup.py`, `storage_check.py`, `inbox_router.py`. The computer must be on and awake.
- **Option B: Claude routines.** Unpack the same steps into Claude Code routines (scheduled tasks in the Claude desktop app): one routine per prompt in `Prompts/` (morning, night, Sunday), each told to run `scripts/day_packet.py` first. Ask the assistant to set them up for you and say what each will cost in usage first.
**A caveat, honestly:** the kit's author has had a lot of trouble getting routines to fire on their own. In practice he usually asks for them by hand (`start`, `night`). Treat a routine as a nice extra and check it ran. Typing the word always works.

## 4. The capture spine (Inbox to Shipped)
Capture anything into `Inbox/` (a text or markdown file; from the phone, a note in that folder). Then:
1. `python3 scripts/inbox_router.py`: each capture becomes a card. High confidence: the route is written to a local file (`LEDGER.md` or `Routed/to todoist.md`) and the capture moves to `Inbox/_processed`. Low confidence: it waits.
2. `python3 scripts/review.py page` (Windows: `py -3 scripts\review.py page`): writes `Review/` with what waits. Answer in chat: `ok 1 3; drop 2; ok rest`.
3. Nothing is ever deleted: dropped captures move to `Inbox/_dropped`.
By default the sorter is **offline** (simple rules, no internet, no cost) and it is honest about being unsure, so expect many cards on the review page at first. A cloud model sorts better; turning that on is your choice (`classifier_provider` in `config.toml`), and everything it sends goes through the privacy gate (section 7).
`todoist` and `calendar` routes only fill a **queue file**. Nothing reaches your task app or calendar until you tell the assistant yes.

## 5. People (the CRM)
One note per person in `People/`. `python3 scripts/crm.py add "Name" --tier 1 --cadence 14` (Windows: `py -3 scripts\crm.py add ...`) (tier 1 closest; cadence is the days between contacts you want), `crm.py touch "Name" "coffee, asked about the move"`, `crm.py due` (who is overdue), `crm.py list`.
Rules: keep only what the person would be fine reading. No health, money or other private details about them. The assistant never changes a tier or cadence without your yes.
Not in v1: pulling people from your messages, photos or voice. Setup asks about those modules (messages, photos, voice, people) and they are **off by default**: the switches exist so your answer is kept, but no importer ships yet.

## 6. Your chats stay on your computer
`scripts/chat_copy.py` keeps a copy of your Claude Code chats (they are cleared after about 30 days otherwise) in your private folder, as the raw files and as readable markdown. It is on by default. **It never uploads anything**: the copies live only on your own computer, in `<vault>-private/chat_copy`, outside the vault so Obsidian Sync does not carry them. Nobody else, including the maintainer, sees them. Delete that folder any time. After an app update, open one readable copy to check the format still reads well.

## 7. The privacy gate
**Is it automatic?** For everything the kit's own scripts send, yes. The one door is `privacy.gate()` in `kitlib/privacy.py`. Every model call goes through it (`kitlib/llm.py`), and so does the research-topic pull (`delta_pull.py`). You do not run it for those. It is **not** a filter on your own chats with Claude: it only sees what a kit script sends. `privacy_check.py` is the by-hand version for any file. (The reel reader sends the audio of a public video to Groq for a transcript and does not go through the gate.) The default mode is **block**.
Before any text goes to a cloud model or a web service, a script calls the gate (`kitlib/privacy.py`). It looks for four things: your own never-send words, health-care record markers, ID and card numbers, and other people's contact details (emails, phone numbers, street addresses, birth dates).
- **block** mode (the default) stops the send and the item stays on your machine, flagged for you. **log** mode lets it through but records what it found. Words from your own never-send list always block.
- It logs categories and counts, never the words themselves (`<vault>-private/privacy/log.jsonl`).
- Tune it in `[privacy]` in `config.toml`: your own words (`extra_terms`), extra health words, words you use innocently (`allow_terms`), categories on or off.
- Check any file yourself: `python3 scripts/privacy_check.py some-file.md` (Windows: `py -3 scripts\privacy_check.py some-file.md`). In your own scripts: `privacy.gate(cfg, text, "what it is for")` before the text leaves.
It is a net with holes, not a guarantee. It misses what it was not told about, and it is no substitute for your judgment. The kit still says: no health-care records and nothing about other people's private lives in the vault.

## 8. Judgment calls: what stays with the model, and why
The assistant is excellent at legwork and poor at being you. These stay with you (or with the assistant only as a draft you decide on):
- **Anything in your own voice.** Journal entries, posts, messages sent as you. The point of a second brain is that your words stay yours; a drafted line filed as yours slowly replaces how you think. The assistant drafts in a `[!ai]` block; you edit and file it.
- **Decisions.** What to drop, what is a priority, who to contact, what to commit to. The assistant lays out the options and its pick and why. It does not choose for you, because the cost of a wrong choice is yours and it cannot know what you are not saying.
- **Health-care and legal matters.** No diagnoses, no treatment or legal advice, no storing records. It can help you prepare questions for the right professional. A model can sound sure and be wrong, and the stakes are not symmetrical.
- **Anything sent to another person.** A draft only. Nothing leaves without your typed yes: a sent message cannot be unsent and speaks for you.
Your rulebook says the same in plain language (`CLAUDE.md`, "Judgment calls"). If you disagree with a line, edit it: the file is yours.

## 9. Cost and limits
Big jobs cost usage on your Claude plan. The rulebook tells the assistant to say what a big job will cost before it starts and wait for your yes. Cloud sorting costs a small amount per card on your own key. Look at a model's price before you pick it.
**The escalation rule:** a review gets one try on the cheap model. A fix gets one try on the cheap model. If a fix fails its check, it goes to the next model up; it never gets a second cheap try, because a second try on the same model mostly repeats the first mistake and spends usage. The rulebook says this too (`CLAUDE.md`, rule 10). The kit has no model-run review or fix step of its own (its review page is yours, a human one), so today this rule governs the assistant's work in chat.
**Your usage log:** every model call the kit's scripts make adds one line to `<vault>-private/usage/log.jsonl`.
- **What it captures:** the time, the provider, the model, the tier (cheap or a step up), tokens in and tokens out, the cost when the provider reports it (OpenRouter does; Anthropic does not, so it says "cost not reported"), a short purpose such as `classify`, and whether the call worked (`ok`). A failed call is logged too.
- **What it never captures:** the prompt, the reply, or any text from your notes. A call the privacy gate blocked is not logged at all, because nothing was sent. Your Claude chats are not in it: they are not made by the kit's scripts, and your plan page meters them.
- **How to read it:** `python3 scripts/usage_report.py` (Windows: `py -3 scripts\usage_report.py`) reads that file and totals the calls, tokens and cost by day, provider, model, tier and purpose. Add `--days 7` for the last week. `contribute.py` puts the same totals (never single lines) in your report. The totals come only from this log, which only the kit's own calls write. Contribute does not read your Claude chats.

## 9b. Max out your bandwidth: examples for finance and business
Most people think they have a token problem. Usually it's the other way round: nothing they set up is useful enough yet to need more tokens. Set up **one automation that is truly useful and can scale**, and then you have a token problem worth having. Then you decide how many tokens to send its way. This kit is the 30%: these examples use only what is in it, plus Claude.

1. **Your strategy as a routine, not a screen.** Write down the rules you already follow (when you buy, when you rebalance, what you never do) as a prompt in `Prompts/`. Once a week the assistant checks your own positions file against your rules and writes one of two things: "nothing to do", or the exact lines that break a rule and why. You place any trade yourself. That's the hours of watching, gone.
2. **A morning brief on your market.** List the companies, sectors and rate decisions you follow in `NOW.md`. The morning routine (`start`) asks Claude to read the public news and filings on them and give you ten lines with links, each tagged with what it means for your rules. Academic papers on your topics come free from `delta_pull.py` (it covers papers only, not news).
3. **A lead engine.** Describe your ideal client or deal in one paragraph. Once a week the assistant drops public signals into `Inbox/` (company news, hiring posts, funding rounds), the router turns each into a card, and `crm.py` keeps who you contacted and who is due. It drafts the openers; you send them.
4. **A ledger per deal, client or sector.** Every area that matters gets its own ledger (`Ledgers/`): each fund, client, side project, idea. The Sunday reset ranks what moves this week. As many areas as you like: a thousand is fine.
5. **Read everything once, cheaply.** Save annual reports, earnings-call transcripts and research in `Raw/`, then `ingest` each one. You get a summary per source and concept pages that link across companies, and `query` answers across all of them, citing your own files. A cheap model makes the first pass and the top model makes the calls (rule 10, "cheap first").
6. **A decision log you learn from.** Every decision gets one line in your daily note: what you did and why. Each Sunday the review compares last month's reasons with what actually happened. What you actually do teaches the system more than what you say you'll do.
7. **Run five, keep one.** Start five small experiments at once (five lead lists, five newsletter angles, five screening rules), each a ledger row with a date. Check them on Sunday, kill the weak ones, and put more into the winner. Each costs a few cents a run; `usage_report.py` shows exactly what each one costs.

What stays yours, always: nothing trades, pays or sends on its own; the assistant drafts and you do it. Client data and anything your firm treats as confidential never goes in the vault: follow your firm's rules, and the privacy gate blocks what it recognises. None of this is investment advice: the rules are yours, and the system only checks and reports.

## 10. Helping improve the kit (about 5 minutes, optional)
`contribute.py` is run by you, by hand; nothing runs it for you and nothing sends it. Run `python3 scripts/contribute.py` (Windows: `py -3 scripts\contribute.py`) after a week. It asks three questions (what you changed, what confused you, what worked), adds counts only, scrubs your name, paths, emails, phone numbers and the names in your People folder, refuses if anything health-related is left, and shows you the report. It writes a file; nothing leaves your computer until you send that file or open a pull request. See `CONTRIBUTE.md`.

## 11. When something looks wrong
- Run `python3 tools/cleanroom_test.py`: it proves a fresh copy works.
- `config problem` or `module is off`: see `INSTALL.md`, Troubleshooting.
- Anything unclear in this tutorial is a bug in the tutorial: say so in your report.

## Legend: what each command does
Run each one as `python3 scripts/<name>.py` (Windows: `py -3 scripts\<name>.py`). Every script also takes `--help` and `--dry-run`.
- **inbox** (`inbox_router.py`): turns each capture in `Inbox/` into a card (what it is, where it goes, confidence). Sure ones are routed; unsure ones wait for review. Or just type `inbox` in the chat.
- **review** (`review.py page`): writes the one review page of cards that need your yes. You answer in chat, for example `ok 1 3; drop 2`.
- **CRM** (`crm.py`): one note per person. `add`, `touch` (log contact), `due` (who is overdue), `list`.
- **day packet** (`day_packet.py morning|night|sunday`): no model. Gathers the day (daily note, NOW, ledger, inbox names, who is due, cards waiting) into one small file the assistant reads instead of many notes.
- **usage report** (`usage_report.py`): totals of the model calls the kit's scripts made (tokens, cost where reported), by day, provider and model. Add `--days 7`.
- **backup** (`backup.py`): copies your vault to a dated backup folder. Nothing is deleted.
- **storage check** (`storage_check.py`): shows how much disk the vault and the private folder use, and warns if it is low.
- **privacy check** (`privacy_check.py some-file.md`): scans a file the way the gate would and lists categories and counts, never the words.
- **contribute** (`contribute.py`): you run it by hand. Writes a scrubbed report (your three answers, counts, usage totals, changed file names). Nothing is sent until you send the file or use `--pr`.
- **build log** (`build_log.py`): a running record of what you change in and around the kit (names and dates, never contents). It checks by itself every time a kit script runs. Add a reason with `build_log.py why "..."`.
- **chat audit** (`chat_audit.py`): counts of your copied chats (per day, asks spotted, how many look routed). Local only; `--model` uses a model on your own computer.
- **folder snapshot** (`folder_snapshot.py`): a local git history of folders you list under `[snapshot] sources` in `config.toml` (your scripts, a research folder). It copies small text and code files into a separate repo folder and commits when something changed, so you can see what changed and when and go back. It never pushes anywhere, and it is off by default (`snapshot = false`). It is not a backup of your vault; use `backup.py` for that.
