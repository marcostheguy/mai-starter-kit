# Tutorial: how the kit works, front to back

Read this once, then do the guided first day in `PLAY-THROUGH.md`. About 15 minutes. (Or open this folder in the Claude desktop app and type `start kit`: Claude walks you through the docs, and asks all its setup questions in one message so you can answer them in one go.)

**Want to know everything the kit can do first?** Pause the tutorial and read the overview, `README.md` (about 5 minutes), then come back here.

**A note on health content.** The kit's author works in health care, so some parts (the privacy gate's health-record markers, the rule about no health records in the vault, the judgment-calls section) are written for health-care professionals. If you are not one, you can skim them. The rest of the kit does not depend on them.

## 1. What you are building
A folder of notes (an Obsidian **vault**) that an AI assistant (Claude, in the desktop app) helps you keep. You write and decide. The assistant sorts, summarizes, links and keeps the books. It follows one rulebook, `CLAUDE.md`, in the vault. It reads it at the start of every chat, so you never re-explain yourself.

The ideas behind this design are on one page in `WHY.md`; read it first if you like to know why before how. The one-page version to pass on is `30-60-100.md`.

**Yes or no, piece by piece.** You never take the whole kit at once. `start kit` shows a checklist and sets up only the pieces you tick; `setup.py` asks about each optional module and leaves the rest off. The review page takes `ok` or `drop` for each item, one at a time. Schedules are turned on one at a time (section 3c). Nothing is on until you say yes, and you can turn any piece off later in `config.toml` (`[modules]`).

**The grounding architecture** (README; WHY ideas 1, 8 and 10). Two things hold the system up:
- **four knowledge layers**: a search database, a graph memory, a code map and the wiki. Each answers a different kind of question; you need one of each, and the tool is your choice. This tier gives you the wiki and local search; the 60% adds and wires the other two.
- **the know layer**: you can see where your data went and whether it was enough (section 7b). It's experimental in v0.4.

Words you will meet:
- **Vault**: the folder Obsidian and the assistant both open.
- **Inbox**: where you drop any capture (a thought, a task, a link). You never sort by hand.
- **Card**: one small record per capture: what it is, where it should go, the next action, and a confidence score.
- **Route**: where a card goes: `ledger` (someday), `todoist` (a task with a date), `calendar` (a time-bound event), `wiki` (something to learn), `drop` (noise).
- **Ledgers**: the someday lists. One per life area in `Ledgers/`, plus `LEDGER.md`, where new rows land until the Sunday reset files them by area.
- **Review page**: the one place the kit asks you anything: low-confidence cards wait there for your yes.
- **Wiki**: notes the assistant writes and keeps (summaries, concepts, people and things), with an Index and a Log.
- **Private folder** (`<vault>-private`): next to the vault, not in it: cards, chat copies, logs. Never synced.

## 1b. The choices, in detail
Each piece below says what it does, gives one example, and names its switch in `config.toml` (`[modules]`). Everything checked against the scripts. You can say no now and yes later.

**The four to start with**
- **Inbox sorter + review page** (`inbox_router.py`, `review.py`; switches `router`, `review`). Every file you drop in `Inbox/` becomes a card: what it is, where it should go (ledger, todoist, calendar, wiki or drop), how sure the kit is. A sure card is filed in a local file (`LEDGER.md` or `Routed/`); an unsure one waits on one numbered page in `Review/`. Nothing is sent anywhere. With the free offline sorter (simple word rules) every card is marked unsure, so each one waits for your `ok`; a cloud sorter (below) gives its own confidence, so a clear capture can pass and be filed on its own. *Example:* you drop a note "renew passport before March". The offline rules propose a to-do. It appears on the review page, you answer `ok 1`, and it is written to a local to-do queue file that your assistant acts on after your yes. A note you do not want, you answer `drop 2`. Nothing is deleted: dropped notes move to `Inbox/_dropped`.
- **Morning, night and Sunday routines** (prompts in `Prompts/`; no switch, you just type the word). The assistant reads one small file the kit builds (`day_packet.py`: your daily note, NOW, open ledger rows, who is due, cards waiting) instead of opening many notes. *Example:* you type `start` at 8am and get a plan for the day in `Daily/`. You type `night` and get a short wrap-up and a first look at tomorrow. You type `sunday` and the week is reviewed and reset. The routines do not run by themselves until you set a timer (section 3c); typing the word always works.
- **A ledger per life area** (`Ledgers/<area>.md`, made by `setup.py` from your areas answer). The someday list for each area, one row per line. *Example:* under Health: "book a dentist visit `due:2026-03-01` `p2`". New captures land in `LEDGER.md` first; the Sunday reset files each into its area. Finished rows move to Done, never deleted.
- **Backups** (`backup.py`; switch `backup`). A full dated copy of your vault in `<vault>-backups`, outside the vault. It keeps seven copies by default and removes the oldest only if you run it with `--prune`. Each copy is the whole vault, so the folder grows. *Example:* after a bad edit, open last night's copy and take the old version of the file.

**The rest, each optional**
- **People** (`crm.py`; switch `crm`). One note per person in `People/`, with how often you want to be in touch. Only what you would be fine with them reading. *Example:* `crm.py add "A Friend" --cadence 30`, then `crm.py touch "A Friend" "coffee"` after you meet; `crm.py due` lists who is overdue. (This is not the `people` answer in `setup.py`; that one is a switch for a later feature.)
- **Chat copies** (`chat_copy.py`; switch `chat_copy`). Claude Code deletes chats after about 30 days. This copies every chat to your private folder, as the original and as readable markdown. It stays on your computer; nothing is uploaded. *Example:* in June you look for how you solved a problem in March, and the chat is still there.
- **Folder snapshots** (`folder_snapshot.py`; switch `snapshot`, off by default; also list the folders under `[snapshot] sources`). A local git history of folders you choose. It copies small text and code files, commits when something changed, and never pushes. It does not back up your vault. *Example:* list your `scripts` folder, and later see what you changed last Tuesday.
- **A cloud sorter instead of the offline one** (`classifier_provider` set to `openrouter` or `anthropic`, plus a key you keep in your keychain). The offline sorter uses simple rules and is free. A cloud model reads the capture and gives its own confidence, so fewer cards may wait for you. Every capture goes through the privacy gate first (section 7), and words in `never_send_terms` never leave your computer. *Example:* the offline rules only match words like "call" or "meeting" and always ask you; a cloud model reads the whole note, and if it is confident enough (0.70 or more by default) the card is filed without a question.
- **Basic voice chat.** Instructions only: the kit does not ship a voice program (see `TIERS.md`). *Example:* you follow the steps and talk to Claude from your desk.
- **Reel reader** (`reel_reader.py`; switch `reel_reader`; 60% tier). Reads a public video: it downloads it, transcribes the voice with Groq, and makes one sheet of a few frames for the assistant to read. Needs yt-dlp, ffmpeg and a Groq key. The audio goes to Groq, so public videos only. *Example:* paste a link to a talk and ask for its main ideas.

**Always on:** the privacy gate. It is not a choice (section 7).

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
**Do you have to say the words?** Yes, by default. Nothing starts by itself: you type `start`, `inbox`, `night` or `sunday` (the assistant may also pick one up from context, such as "let's sort my inbox", but do not count on it). Sections 3b and 3c show how to make them run on their own.
**Cheap routines: the packet.** Before each routine, the prompt has the assistant run `scripts/day_packet.py` (morning, night or sunday). It is a small script with no model in it: it gathers today's daily note, `NOW.md`, the open ledger rows, the Inbox file names, who is due in your People folder and the cards waiting for review into one file in your private folder, and the assistant reads that one file instead of opening each note. It costs nothing to run and saves the assistant many file reads. You can run it yourself and read it: `python3 scripts/day_packet.py morning --dry-run` (Windows: `py -3 scripts\day_packet.py morning --dry-run`; read every `python3` in this tutorial as `py -3` there).

## 3b. Routines on their own: two options
Both are optional. Pick one, or neither.
- **Option A: timer scripts.** A scheduled job on your computer runs a script at a set time: launchd (or cron) on a Mac, Task Scheduler on Windows (see `INSTALL.md`, section 6). Good for the no-model scripts: `day_packet.py`, `backup.py`, `storage_check.py`, `inbox_router.py`. The computer must be on and awake.
- **Option B: Claude routines.** Unpack the same steps into Claude Code routines (scheduled tasks in the Claude desktop app): one routine per prompt in `Prompts/` (morning, night, Sunday), each told to run `scripts/day_packet.py` first. Ask the assistant to set them up for you and say what each will cost in usage first.
**A caveat, honestly:** the kit's author has had a lot of trouble getting routines to fire on their own. In practice he usually asks for them by hand (`start`, `night`). Treat a routine as a nice extra and check it ran. Typing the word always works.

## 3c. Turn the schedules on, one at a time
Do this in one sitting, in this order, and do not move to the next piece until `python3 scripts/schedules.py status` shows the one you just set up as `ok` (run its command once by hand first, so there is a first run to see). Nothing here is on until you do it; the tool that checks it is `schedules.py status` (Windows: `py -3 scripts\schedules.py status`). It lists every piece below with when it last ran and says LATE if it missed its time.
**The build log needs no schedule.** It checks itself every time any kit script runs.
**For every piece, `python3 scripts/schedules.py hint NAME` prints the exact setup for your own folders:** the Mac launchd file (save it in `~/Library/LaunchAgents/`, then `launchctl load` it), the Windows Task Scheduler one-liner (`schtasks`), and the Claude routine text. Below, each piece says what it does for you, when to run it, and how to check it. Output of timer runs lands in `<vault>-private/logs/NAME.log`. The computer must be on and awake at that time; a missed run shows as LATE, and running the command by hand fixes it. Claude routines may not fire on their own (see 3b): if `status` says LATE, ask for it by hand.

### Step 1: morning
- **What it does for you:** gathers your day into one small file for the morning prompt (an assistant prompt: the timer only prepares its packet, a Claude routine runs the whole prompt).
- **When:** daily 07:00.
- **Run it once now:** `python3 scripts/day_packet.py morning`
- **Set it up:** `python3 scripts/schedules.py hint morning`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `morning  ok`, and a file `<date> morning.md` is in `<vault>-private/packets/`.

### Step 2: night
- **What it does for you:** gathers the day for the night prompt (an assistant prompt: the timer only prepares its packet, a Claude routine runs the whole prompt).
- **When:** daily 21:30.
- **Run it once now:** `python3 scripts/day_packet.py night`
- **Set it up:** `python3 scripts/schedules.py hint night`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `night  ok`, and a file `<date> night.md` is in `<vault>-private/packets/`.

### Step 3: sunday
- **What it does for you:** gathers the week for the Sunday reset (an assistant prompt: the timer only prepares its packet, a Claude routine runs the whole prompt).
- **When:** Sundays 09:00.
- **Run it once now:** `python3 scripts/day_packet.py sunday`
- **Set it up:** `python3 scripts/schedules.py hint sunday`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `sunday  ok`, and a file `<date> sunday.md` is in `<vault>-private/packets/`.

### Step 4: chat_copy
- **What it does for you:** keeps your Claude chats past the 30-day clean-up.
- **When:** daily 22:00.
- **Run it once now:** `python3 scripts/chat_copy.py`
- **Set it up:** `python3 scripts/schedules.py hint chat_copy`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `chat_copy  ok`, and new files appear in `<vault>-private/chat_copy/`.

### Step 5: chat_audit
- **What it does for you:** counts your chats and asks, so dropped asks show up.
- **When:** Sundays 22:15.
- **Run it once now:** `python3 scripts/chat_audit.py`
- **Set it up:** `python3 scripts/schedules.py hint chat_audit`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `chat_audit  ok`, and `<vault>-private/chat_audit/chat audit.md` has a fresh table.

### Step 6: usage_report
- **What it does for you:** totals what your model calls cost this week.
- **When:** Sundays 09:30.
- **Run it once now:** `python3 scripts/usage_report.py --days 7`
- **Set it up:** `python3 scripts/schedules.py hint usage_report`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `usage_report  ok`, and the log `<vault>-private/logs/usage_report.log` has the week's totals.

### Step 7: delta_pull
- **What it does for you:** pulls new public research on your topics. Off by default: turn on `delta_pull = true` under `[modules]` in `config.toml` first.
- **When:** daily 06:30.
- **Run it once now:** `python3 scripts/delta_pull.py`
- **Set it up:** `python3 scripts/schedules.py hint delta_pull`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `delta_pull  ok`, and a `delta <date>.csv` is in your delta folder.

### Step 8: backup
- **What it does for you:** copies your vault to a dated backup folder.
- **When:** daily 23:00.
- **Run it once now:** `python3 scripts/backup.py --prune`
- **Set it up:** `python3 scripts/schedules.py hint backup`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `backup  ok`, and a new dated folder is in your backup folder.

### Step 9: storage_check
- **What it does for you:** checks disk space and broken links.
- **When:** Sundays 08:00.
- **Run it once now:** `python3 scripts/storage_check.py`
- **Set it up:** `python3 scripts/schedules.py hint storage_check`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `storage_check  ok`, and the log `<vault>-private/logs/storage_check.log` shows free disk and broken links.

### Step 10: models_refresh
- **What it does for you:** lists the free models that are available. Off by default: turn on `models_refresh = true` under `[modules]` in `config.toml` first.
- **When:** Mondays 07:00.
- **Run it once now:** `python3 scripts/models_refresh.py`
- **Set it up:** `python3 scripts/schedules.py hint models_refresh`, then follow its Mac, Windows or Claude routine part (pick one).
- **Check it ran:** `python3 scripts/schedules.py status` shows `models_refresh  ok`, and a `free models <date>.md` is in `<vault>-private/models/`.

When every row of `status` says `ok` (or `off` for pieces you chose not to use), you are done. Run `status` again after a week: anything LATE is the thing to fix first.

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

**Be honest with yourself about the filter.**
- It is only as good as you tune it, and tuning takes real time. Run `privacy_check.py` on a week of your own notes, add your own never-send words, and run it again until it stops missing things. Plan for that time; it is not a one-minute setting.
- It does not see your own chats with Claude. Anything you type to a cloud model leaves your machine, and you are already splashing more of your data around than you can picture: the filter only narrows that.
- Turn model training off with your AI provider. In Claude, ask it: "how do I turn off training?" and do what it says.
- Providers keep copies of chats for a while even with training off, and how long depends on your plan. Check your provider's own privacy page; don't take the kit's word for it.

## 7b. The know layer (experimental, v0.4)
The privacy gate decides what may leave. The know layer records what did. Each record holds names, counts and labels, never your words, and stays in `<vault>-private/know/`, one file per day.
- **Routing card:** written by the kit's model-call code itself (not by the assistant describing what it did), one per call. It says what kind of input it was, whose data it was (yours, someone else's, mixed), its privacy class, where it went, which model, tokens and cost. Instead of the text, it keeps a scrambled fingerprint made with a key only your computer has.
- **Build card:** one per step of your build log. `python3 scripts/build_log.py why "what and why" --project NAME` writes the why line and the card together.
- **Receipt:** one per task, joining its cards. It says **verified**, **partial** or **unknown**, and it never calls itself verified.
- **See it:** `python3 scripts/know_report.py day` (the day in one line, plus a table by project) · `know_report.py card ID` (one card) · `know_report.py project NAME --write` (that project's log page).
- **Routing by kind of data** starts in log-only mode (`[know] enforce = false`): nothing changes, and each card shows what the route table would have done. With `enforce = true`, personal text goes to your local model (or waits if you have none), and health records and your never-send words go nowhere.
- **Experimental:** the fields and commands may change between versions. If something reads wrong, say so through `contribute.py` (section 10).
- **Not covered yet:** your own chats with the assistant. They aren't made by the kit's scripts; a hook for them is next.

## 8. Judgment calls: what stays with the model, and why
The assistant is excellent at legwork and poor at being you. These stay with you (or with the assistant only as a draft you decide on):
- **Anything in your own voice.** Journal entries, posts, messages sent as you. The point of a second brain is that your words stay yours; a drafted line filed as yours slowly replaces how you think. The assistant drafts in a `[!ai]` block; you edit and file it.
- **Decisions.** What to drop, what is a priority, who to contact, what to commit to. The assistant lays out the options and its pick and why. It does not choose for you, because the cost of a wrong choice is yours and it cannot know what you are not saying.
- **Health-care and legal matters.** No diagnoses, no treatment or legal advice, no storing records. It can help you prepare questions for the right professional. A model can sound sure and be wrong, and the stakes are not symmetrical.
- **Anything sent to another person.** A draft only. Nothing leaves without your typed yes: a sent message cannot be unsent and speaks for you.
Your rulebook says the same in plain language (`CLAUDE.md`, "Judgment calls"). If you disagree with a line, edit it: the file is yours.

## 9. Cost and limits
Big jobs cost usage on your Claude plan. The rulebook tells the assistant to say what a big job will cost before it starts and wait for your yes. Cloud sorting costs a small amount per card on your own key. Look at a model's price before you pick it.
**When the assistant builds without asking (the build-ask threshold).** Asking before every small thing wastes your time; never asking wastes your money and your trust. So there's a line, written in your rulebook (`CLAUDE.md`, rule 7). The numbers are a starting point: change them to suit you.
- **It builds without asking** only when all of these are true: the job is small (under about 500,000 tokens of your Claude plan, and under $1 on any paid key); it only makes new files or works in its own sandbox; it installs and downloads nothing; it sends, pushes and publishes nothing; and it's easy to undo.
- **It asks first, in one line** (what it will do, what it costs, what it delays) when any of these is true: the job is bigger than that; it needs more than 3 helpers; it installs or downloads anything; it changes a schedule, a routine, a setting or the rulebook; it touches your own notes; or it sends, pushes or publishes anything.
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

## 10. Helping improve the kit: contribute is the usage policy (about 5 minutes)
**What it is.** Everyone who uses the kit finds fixes and better ways of doing things. `contribute.py` is how those come back, so the whole group builds the kit together instead of each person paying (in time and tokens) to solve the same problem alone. You send a scrubbed report; the maintainer runs it in a sandbox, tests it, and merges whatever is useful for everyone into the next build. That way the group crowdsources the building, and by proxy the token cost: what you spent on a fix is spent once, for everyone.
**When to run it.** After your first week. Then once a week, or after any change worth sharing (a prompt that works better, a script you fixed, something that confused you).
**How.** You run it by hand; nothing runs it for you and nothing sends it. Run `python3 scripts/contribute.py` (Windows: `py -3 scripts\contribute.py`). It asks three questions (what you changed, what confused you, what worked), adds counts only, scrubs your name, paths, emails, phone numbers and the names in your People folder, refuses if anything health-related is left, and shows you the report. It writes a file; nothing leaves your computer until you send that file or open a pull request. See `CONTRIBUTE.md`.

## 11. When something looks wrong
- Run `python3 tools/cleanroom_test.py`: it proves a fresh copy works.
- `config problem` or `module is off`: see `INSTALL.md`, Troubleshooting.
- Anything unclear in this tutorial is a bug in the tutorial: say so in your report.

## 12. The 12 documents, in a sentence or two each
The kit has twelve documents: three at the top of the folder and nine in `docs/`. (`config.example.toml` and `setup.py` are settings and a script, not documents.) Read in this order if you read them all.
1. **`README.md`**: the overview. What the kit is, the trade it is built on, what it does, how to start, and a map of the folder.
2. **`CLAUDE.md`** (top of the folder): the instructions Claude follows when you type `start kit`: what to ask, in what order, and the rules it keeps. Your own vault gets a different rulebook of the same name, written by `setup.py`.
3. **`CHANGELOG.md`**: what changed in each version, newest first.
4. **`docs/WHY.md`**: the one root idea and ten ideas behind the design, one short paragraph each.
5. **`docs/TUTORIAL.md`**: this page. How the kit works, front to back.
6. **`docs/30-60-100.md`**: the one-page version to pass on: what the free 30% gives you, what the 60% and 100% are meant to add.
7. **`docs/TIERS.md`**: the detailed manual for the three tiers, and what exists today against what is only planned.
8. **`docs/INSTALL.md`**: step-by-step install for Mac or Windows, the phone, and where to keep keys.
9. **`docs/PLAY-THROUGH.md`**: your first day, one step at a time, with what you should see at each step.
10. **`docs/FRONT-DOOR.md`**: why there is one way in: the Claude desktop app opened on your vault, and the word `start`.
11. **`docs/CONTRIBUTE.md`**: how `contribute.py` writes a scrubbed report of what you found, and sends nothing until you do.
12. **`docs/BUDDIES.md`**: a small table for pairing up friends to install together.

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
- **contribute** (`contribute.py`): the usage policy (section 10); you run it by hand, after your first week and then weekly. Writes a scrubbed report (your three answers, counts, usage totals, changed file names). Nothing is sent until you send the file or use `--pr`.
- **schedules** (`schedules.py status|hint NAME|list`): shows every piece that can run on a schedule, when it last ran, and which are late; `hint` prints the exact timer setup. See 3c.
- **build log** (`build_log.py`): a running record of what you change in and around the kit (names and dates, never contents). It checks by itself every time a kit script runs. Add a reason with `build_log.py why "..."`.
- **know report** (`know_report.py day|card ID|project NAME`): the know layer's records (experimental): where each model call's data went, by name and count, never the text. See 7b.
- **chat audit** (`chat_audit.py`): counts of your copied chats (per day, asks spotted, how many look routed). Local only; `--model` uses a model on your own computer.
- **folder snapshot** (`folder_snapshot.py`): a local git history of folders you list under `[snapshot] sources` in `config.toml` (your scripts, a research folder). It copies small text and code files into a separate repo folder and commits when something changed, so you can see what changed and when and go back. It never pushes anywhere, and it is off by default (`snapshot = false`). It is not a backup of your vault; use `backup.py` for that.
