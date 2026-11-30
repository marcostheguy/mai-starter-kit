# The three tiers: 30 / 60 / 100

Draft, 2026-11-24, revised 2026-11-30. These are maturity estimates, not measurements: there is no finished 100%. **The one-page version to pass on is `30-60-100.md`; this page is the detailed manual.**

**Where it starts: the trade** (README; WHY, "The root idea"). Every powerful tool trades your privacy, your agency and your understanding for capability. Each tier gives you more capability while you keep deciding, task by task, how much of those three you give, and seeing what you gave.

**What this is, in one line** (a friend's read after his first walk-through, 2026-11-30; the maintainer calls it the easiest way to explain the whole thing): one tool for any task, which uses the cheapest model that can do it, works out what it still needs from you, and lets you **know** where your data went and that it was enough.

- **30% = the basic processing layer.**
- **60% = the skill architecture** (the input layer and the output layer, packaged as skills), **then the harness of harnesses.**
- **100% = your own AI bubble:** a continuous conveyor belt that processes everything around you and everything relevant to you, at full bandwidth, behind a polished interface on all your devices.

**The "know" part grows with each tier** (see WHY ideas 6 and 8):
- At 30%, a receipt for every task the kit runs: what of yours was read (names and counts), what the privacy gate held back, which model saw the rest, and what it cost. *Experimental in v0.4: every kit model call already writes a routing card; receipts aren't joined per task automatically yet.*
- At 60%, the same receipt across every harness and lane.
- At 100%, a live receipt that never stops.

**The three records behind it** (WHY idea 8): a work log for each project plus one global log, a diagram for each project, and a routing card for every input step. Build cards (steps in the work log) link to the routing cards of the inputs they used.
- **The 30% explains and instructs all three.** It ships the formats, the assistant's rules and small scripts, so even the free tier shows its own work.
- **The 60% makes them automatic** across every harness, and draws them live.
- **Why both tiers:** the weekly network merge (60%) is built from the work logs and cards people send. If the free tier didn't write them, there would be nothing good to merge.

## Where the 30% stands today (v0.4, experimental), honestly
None of the nine ideas in the one-line description above is fully built yet. This is what exists:

| The idea | In the kit today | Status |
|---|---|---|
| One tool for any task, cheapest model first | The rule (WHY 5); the code calls one cloud model you configure, plus a local model for one line | rule only |
| Pulls in new models, evolves | `models_refresh.py` lists new free models (you pick); `contribute.py` sends improvements back | partial |
| Voice | Instructions only (below) | not built (by design at 30%) |
| Learns from your own habits | The usage log, the chat audit and the build log collect it; nothing feeds it back yet | partial |
| Works out what it still needs from you | Not built (closest: the setup interview, the review page) | missing |
| Shows it had all the relevant data | Not built | missing |
| Shows where your data went | A routing card on every kit model call (v0.4): kind, whose data, where it went, model, tokens, never the text; build cards from the build log; receipts in the code, not joined per task yet | partial, experimental |
| Safer than the companies' own chat apps | The gate covers the kit's calls, not your own chats with the assistant | partial |
| All personal data gated; the assistant picks the model | The gate blocks or logs. Routing by kind is built (v0.4) but log-only by default: each card says what it would have done; `[know] enforce = true` makes personal text go to a local model or wait, and health records go nowhere | partial, experimental |

**v0.4 so far (experimental):** routing cards on every kit model call, build cards, receipts, routing by kind of data (log-only by default), per-project log pages. **Next:** a receipt for your own chats with the assistant (a hook), receipts that read their cards from disk, the "what I still need from you" step, the build diagram index, and one day hub page linking the day's work log, routing index and diagram index.

## How you get there: 0 → 30 → 60% and up (planned, not built yet)
A server that installs the maintainer's whole system on your computer, so you end up with exactly the same setup. It walks you through every install step the maintainer has done and checks in with you along the way. With your OK it takes over your screen (computer use) and does the steps itself. The final click, every sign-in and every password stay yours. Then it keeps going as a loop: the maintainer mixes and polishes the best of his products into a new build, it goes onto your machine, you run it and add a little, and what you improve passes back (`contribute.py`). Each round gets better for everyone.

## 30%: the basic processing layer (free)
This is the starter kit: everything in this repository. It processes what you give it and keeps your vault tidy. Python standard library only, so it runs the same on Mac and Windows.
- The vault template, a short rulebook, a ledger per life area, and the morning, night and Sunday routines (with the no-model day packet).
- The inbox router and the one review gate.
- A CRM: one page per person in `People/` (`scripts/crm.py`: add, touch, due, list).
- The privacy gate, the chat copier, backups, folder snapshots.
- **Voice chat, the basic version** (instructions only, below).
- The usage log, and `contribute.py` to send improvements back.

### The basic voice chat (30%, instructions only)
The kit does not ship a voice program. It points you to one you build in about an hour:
1. **Speech out:** install Kokoro, a free open voice model that runs on your own computer (search "Kokoro TTS" on GitHub or Hugging Face; many small wrappers exist). **Check** the current install steps there: they change.
2. **Speech in:** any speech-to-text (Whisper running locally, or a cloud one such as Groq's).
3. **The brain, in layers:** Claude Haiku answers first, because it is fast and cheap. Anything harder is handed down to a deeper model (Sonnet or Opus, or a cheaper model through OpenRouter). Haiku is the upper layer; the deeper models sit under it.
4. **Plug it into Claude:** the voice program sends what you said as text to Claude (the API, or Claude Code) and speaks the reply.
Caveats: this works best on a **Mac Mini** (or another computer that stays on and has memory to spare). A voice that listens all day and can act is a security risk: keep it out of your private folders. If you do not care about that, you can use the Hermes agent voice or a "Jarvis"-style voice project instead and plug that in. Run text through the privacy gate before it leaves your machine (`privacy.gate`).

## 60%: the skill architecture, then the harness of harnesses (paid, "advanced")
**To join: $250 if you are a student, $500 if you are working.** The 60% is private: neither its code nor its builds are public. They go only to people who have joined. What it fundamentally buys you: **continuous updates from the whole network** of people using this system. Every friend's fixes and improvements (sent back with `contribute.py`) are merged, tested and shipped to everyone as new builds. It also includes **an onboarding session**.
- **Where the merging happens:** the maintainer merges and runs every build on his own Mac Mini, which this tier helps buy, so each build has run on one machine before it reaches yours.
- **How a new build reaches you (revised 2026-11-30):** the 60% lives on the maintainer's machine. Everyone who paid toward that hardware gets each new build from it, so they always run the newest version. Once a week, the build logs and contributions people chose to send (each through `contribute.py`, with their typed yes; nothing is ever pulled) are extracted, merged and tested there. They go into the next 60% build, and whatever suits the free tier goes back into the 30% repository. **Later (planned):** everyone gets their own hardware for their own computation, and the network runs across those machines.

**The skill architecture** is what the 60% mainly is: every capability below (the input layer, the output layer, voice) packaged as a skill your assistant loads when a task needs it, so the tools plug together instead of sitting as separate scripts.

**The harness of harnesses** is the next step: one place that runs many agent harnesses side by side, one per project or process, each with its own models and agents. It sends each job to the cheapest harness that can do it, and shows every step as it happens so you can stop or reroute it. Not built.
- **Or run it yourself:** get a server (or any computer that stays on) and merge and run the network's builds there as a personal skill. That helps everyone: one more machine that tries each build.
- **Contribute earnestly and you don't pay for the hardware.** Real reports and fixes through `contribute.py` count.

**The knowledge stack: the four layers, wired together** (README, "The grounding architecture"; WHY idea 10). Every 60% install has one tool in each layer, set up in the onboarding session:
- a **search database**: one local index of everything you have, searched first and for free;
- a **graph memory** for how your documents connect (the maintainer's pick: Cognee);
- a **code map** for anything you build (the maintainer's pick: Graphify), so build helpers read a one-page map instead of whole files;
- **the LLM wiki** (Karpathy's pattern), already in the 30%, now fed by the other three.

You can bring your own tool for any layer. What the 60% guarantees is that all four are there and that your assistant knows which one to ask.

**Orchestration, wired in.** At 30% "cheapest first" is a rule the assistant follows (WHY 5). At 60% it's how every job runs: the cheapest model that can do it gets it, with the least information it needs; if it can't, the next model up gets it, then the next, one step at a time. Your local search is always step zero, and new models join the ladder as they appear. Each step is on the task's receipt.

**The input layer** captures everything and processes your history, then connects it:
- Your old documents and journals, brought in and processed.
- Your messages, read in one place and connected to the people in your notes. Every send waits for your yes.
- Your timeline, connected to all of it.

**Timeline reconstruction, and looking ahead.** The 30% has a daily and a weekly routine. At 60% those build into a ladder of reviews: the day before and the day after, the week before and the week after, then the month, the quarter and the year before and after. Each review is written from the ones below it, so step by step your whole timeline is reconstructed, and each forward look plans the next stretch against it. The maintainer's covers about 15 years.

**The output layer** is the suite of tools built on top:
- **The advanced package:** the **reel reader** (`scripts/reel_reader.py`, reads a public video without watching it; needs yt-dlp, ffmpeg and a Groq key). The code file ships in the repository today, but it is a 60% feature: treat it as part of this tier, not the starter kit. The package also carries the four guide documents (TUTORIAL, PLAY-THROUGH, INSTALL, this page) and a walk-through of the advanced setup.
- **Voice chat, the optimized version (second stage):** the basic voice chat above, upgraded: all your skills wired in, so it can do whatever you ask at any time. The 30% tier only points you to how to get your own voice chat.
- **Outputs:** turn your notes into video (HTML to video), voiceover and graphics.
- **The canvas:** one unlimited canvas over your notes, plans and projects, once it is polished.
- **Your agents and APIs sheet:** one page listing every model, API, subscription and connector you use, with what each costs and what data it may see. Your assistant reads it to pick the cheapest tool that is allowed for each job. We build yours together in the onboarding session.
- Continuous updates, curated contributions from the group, and the onboarding session for everything else.

## 100%: your own AI bubble (the goal, not built)
In the maintainer's words (2026-11-30): you go into your own AI bubble, with a continuous conveyor belt processing everything around you and everything relevant to you that could possibly exist. Five parts:
- **The past, sorted perfectly and continuously:** every old note, journal, message and file, sorted, and kept sorted as it grows.
- **The present, captured completely:** total real-time capture (what you say and hear, your screen, your messages, your sensors), with nothing missed.
- **Filtered at maximum bandwidth:** everything coming in is checked live for personal material and filed away by class, so personal data only ever goes where you allow.
- **Compute on demand:** when a job is bigger than your own machine, the system rents servers by itself, or puts tokens into the right infrastructure out of everything available.
- **Polished:** every tool at full bandwidth, behind one interface that works seamlessly across your devices.

**Obstacles: the hard problems, none of them solved yet** (2026-11-30)
1. **Money.** Renting servers by itself means spending money by itself. Current answer: it spends only inside a budget you set, and anything over that waits for your yes.
2. **Other people.** Total capture records everyone around you, not just you. Current answer: their words and data pass the same gate as yours, and some places (a workplace with confidential records, a friend who didn't agree) are never captured.
3. **Attention.** A system that processes everything should take less of your attention, not more. Current answer: the conveyor runs without you, and one switch turns capture off; you always know when it is on.
4. **Completeness can't be proven, only shown.** The honest version is coverage: what it searched, found, used and skipped, and why. A receipt is only as honest as what writes it, so it comes from the logs, never from a model describing itself.
5. **The build machine is everyone's supply chain.** One bad contribution could reach every member. The answer: tests, a second model family reviewing every build, the maintainer's machine running each build before anyone else, and signed releases.
6. **Regulated data.** Health and biometric data, especially in therapy, fall under health-privacy law. That work stays outside the kit until it is handled properly.

Beyond that there is no end point: a world you can walk through instead of a list of files, assistants that answer live, and whatever the group builds next.

## When (planned)
- **30%:** v0.4, with the know layer (experimental), in the first week of December 2026.
- **60%:** the paperwork to join from 2026-12-06; the first 60% builds after the maintainer is back from travel, in January 2027.
- **100%:** no date. The six obstacles above come first.

Any piece of any tier can be rebuilt as needed. The conceptual framework is what matters.
