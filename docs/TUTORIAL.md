# Tutorial: how the kit works, front to back

Read this once, then do the guided first day in `PLAY-THROUGH.md`. About 15 minutes.

## 1. What you are building
A folder of notes (an Obsidian **vault**) that an AI assistant (Claude, in the desktop app) helps you keep. You write and decide. The assistant sorts, summarizes, links and keeps the books. It follows one rulebook, `CLAUDE.md`, in the vault. It reads it at the start of every chat, so you never re-explain yourself.

The ideas behind this design are on one page in `WHY.md`; read it first if you like to know why before how.

Words you will meet:
- **Vault**: the folder Obsidian and the assistant both open.
- **Inbox**: where you drop any capture (a thought, a task, a link). You never sort by hand.
- **Card**: one small record per capture: what it is, where it should go, the next action, and a confidence score.
- **Route**: where a card goes: `ledger` (someday), `todoist` (a task with a date), `calendar` (a time-bound event), `wiki` (something to learn), `drop` (noise).
- **Ledger** (`LEDGER.md`): the one list of everything you might do someday.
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
**Cheap routines: the packet.** Before each routine, the prompt has the assistant run `scripts/day_packet.py` (morning, night or sunday). It is a small script with no model in it: it gathers today's daily note, `NOW.md`, the open ledger rows, the Inbox file names, who is due in your People folder and the cards waiting for review into one file in your private folder, and the assistant reads that one file instead of opening each note. It costs nothing to run and saves the assistant many file reads. You can run it yourself and read it: `python3 scripts/day_packet.py morning --dry-run` (Windows: `py -3 scripts\day_packet.py morning --dry-run`; read every `python3` in this tutorial as `py -3` there).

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
- **How to read it:** `python3 scripts/usage_report.py` (Windows: `py -3 scripts\usage_report.py`) reads that file and totals the calls, tokens and cost by day, provider, model, tier and purpose. Add `--days 7` for the last week. `contribute.py` puts the same totals (never single lines) in your report.

## 10. Helping improve the kit (about 5 minutes, optional)
Run `python3 scripts/contribute.py` (Windows: `py -3 scripts\contribute.py`) after a week. It asks three questions (what you changed, what confused you, what worked), adds counts only, scrubs your name, paths, emails, phone numbers and the names in your People folder, refuses if anything health-related is left, and shows you the report. It writes a file; nothing leaves your computer until you send that file or open a pull request. See `CONTRIBUTE.md`.

## 11. When something looks wrong
- Run `python3 tools/cleanroom_test.py`: it proves a fresh copy works.
- `config problem` or `module is off`: see `INSTALL.md`, Troubleshooting.
- Anything unclear in this tutorial is a bug in the tutorial: say so in your report.
