# The three tiers: 30 / 60 / 100

Draft, 2026-11-24. These are maturity estimates, not measurements: there is no finished 100%.

- **30% = the basic processing layer.**
- **60% = the input layer and the output layer.**
- **100% = polished, running at full bandwidth with every tool, on a polished UI that works seamlessly across your devices.**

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

## 60%: the input layer and the output layer (paid, "advanced")
**$250 total, or 2 × $125.** What it fundamentally buys you: **continuous updates from the whole network** of people using this system. Every friend's fixes and improvements (sent back with `contribute.py`) are merged, tested and shipped to everyone as new builds. It also includes **an onboarding session**.
- **Where the merging happens:** the maintainer merges and runs every build on his own Mac Mini, which this tier helps buy, so each build has run on one machine before it reaches yours.
- **Or run it yourself:** get a server (or any computer that stays on) and merge and run the network's builds there as a personal skill. That helps everyone: one more machine that tries each build.
- **Contribute earnestly and you don't pay for the hardware.** Real reports and fixes through `contribute.py` count.

**The input layer** captures everything and processes your history, then connects it:
- Your old documents and journals, brought in and processed.
- Your messages, read in one place and connected to the people in your notes. Every send waits for your yes.
- Your timeline, connected to all of it.

**The output layer** is the suite of tools built on top:
- **The advanced package:** the **reel reader** (`scripts/reel_reader.py`, reads a public video without watching it; needs yt-dlp, ffmpeg and a Groq key). The code file ships in the repository today, but it is a 60% feature: treat it as part of this tier, not the starter kit. The package also carries the four guide documents (TUTORIAL, PLAY-THROUGH, INSTALL, this page) and a walk-through of the advanced setup.
- **Voice chat, the optimized version (second stage):** the basic voice chat above, upgraded: all your skills wired in, so it can do whatever you ask at any time. The 30% tier only points you to how to get your own voice chat.
- **Outputs:** turn your notes into video (HTML to video), voiceover and graphics.
- **The canvas:** one unlimited canvas over your notes, plans and projects, once it is polished.
- **Your agents and APIs sheet:** one page listing every model, API, subscription and connector you use, with what each costs and what data it may see. Your assistant reads it to pick the cheapest tool that is allowed for each job. We build yours together in the onboarding session.
- Continuous updates, curated contributions from the group, and the onboarding session for everything else.

## 100%: polished, at full bandwidth
Every tool available, running at the maximum possible bandwidth, behind a polished interface that works seamlessly across your devices. This is the goal, and it is not built yet. Beyond that there is no end point: a world you can walk through instead of a list of files, assistants that answer live, and whatever the group builds next.
