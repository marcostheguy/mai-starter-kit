# Why it is built this way

One root idea and ten ideas sit behind the kit. Each is short here; the tutorial shows where it shows up.

**The root idea: the trade.** Every time you use a very powerful tool, you trade your privacy, your agency and your understanding for its capability. The big AI systems wrap the chips, and you pay to use those chips partly with those three things, which will be worth far more than the capability as capability keeps rising and open-source models catch up. Even if open source stops improving, you still decide how much of them you give up. The kit is a wrapper you own around those systems, so you make that decision task by task and can see what you gave. Every idea below serves it: the gate (6) guards your privacy; the three speeds and building your own tools (4, 9) keep your agency; the wiki, who-wrote-what and the know layer (1, 3, 8, 10) keep your understanding.

**1. The assistant keeps a wiki, you curate it.** Most note tools make you do the filing. Here the assistant reads what you save, writes summaries, links ideas, keeps an index and a log, and you decide what matters. This is the "LLM wiki" pattern (Andrej Karpathy's phrase). The effort of keeping a second brain is the usual reason people quit; moving that effort to the assistant is the point. (Tutorial section 1.)

**2. Three layers, never mixed.** Raw sources (what others wrote), your own words, and the assistant's wiki live apart. If they blur, you can no longer tell what you think from what you were told. (Tutorial section 2.)

**3. Every note says who wrote it.** Yours, the assistant's, mixed, or from outside: one line at the top of each note. Later you can search only your own thinking, or check a claim back to its source. The assistant never writes inside your blocks. (Tutorial section 2; the rulebook, "Who wrote what".)

**4. Three speeds.** Archive work (sorting, summarizing old material) is almost all the assistant's. Learning notes are about half and half: it connects and quizzes, you write the lasting note. Your own voice (journal, posts, messages as you) is none of its: it may draft, you write. The more a thing is you, the less it should be automated. (Tutorial section 8, Judgment calls.)

**5. Cheapest tool first, climb only when needed.** Search your own notes locally first. Then free or cheap models. The big model last, for the few jobs that need it: deciding, planning, writing in your voice. A fix that fails gets one step up, not a second cheap try. Most of a second brain is routine, and routine should cost almost nothing. The usage log shows what you actually spent. (Tutorial section 9.)

**6. Gate what leaves your computer.** Local first. Anything bound for a cloud model passes a privacy check first (your own never-send words, health-record markers, ID numbers, other people's contact details). Nothing is sent to another person without your typed yes. Your chats and logs stay in a private folder outside the vault. A gate is a net with holes, so the kit also keeps health-care records and other people's private lives out of the vault in the first place. (Tutorial sections 6, 7 and 8.) **All personal data is gated, and the assistant decides which model may see it** (the maintainer's rule, 2026-11-30): personal material goes only to a model running on your own computer, public material may go to a cheap cloud model, and health records go to none. You should not have to decide this on every call; you can always overrule it. *(v0.4, experimental: the gate blocks or logs, and sorting by kind is built but log-only by default, so each routing card says what it would have done; `[know] enforce = true` in `config.toml` makes personal text go to a local model or wait.)*

**7. Search before you build, and a tool is not done until something runs it.** Before making a new script, page or rule, look for one you already have and build on it. And a new tool counts only when something calls it: a routine, a prompt, a schedule. A script nobody runs is a note to self. That is why each routine prompt starts by running the packet script, and why the pieces are small and few. (Tutorial section 3.)

**8. You know where your data went, and that it was enough (the "know layer").** However clever the models get, you should be able to see, for any task: what of yours was used, which model saw it, what the gate held back, and whether everything the task needed was there (and if not, what it still needs from you). A friend put it this way after his first walk-through: *"the innovative point: this tech gives the user to KNOW that its given it the correct and relevant information and also to KNOW that its being used for the task at hand."* *(Today the privacy log and the usage log record every kit model call: purpose, model, cost, and what was flagged, never the text. A per-task receipt that joins them, and a "what I still need from you" step, are planned, not built.)* The know layer keeps three records for every project:
- a **work log**: one line for every step, with why it was done; one log per project, plus one global log across all of them;
- a **diagram** of how the project works;
- a **routing card** for every input step: what came in (by name, never the text), its kind and privacy class, where it went, which model acted, and how sure the assistant was.

Each **build card** (one step of the work log) links to the routing cards of the inputs it used. *(Today, v0.4, experimental: every kit model call writes a routing card, and `build_log.py why` writes a build card, both in `<vault>-private/know/`. Receipts and per-project log pages exist in the code (`kitlib/know.py`, `scripts/know_report.py`), but they aren't joined up per task automatically yet. Your own chats with the assistant are outside it until the main-chat hook comes.)*

**9. Plan for both extremes.** The maintainer's view, from a talk with a doctor friend who spends hours a day on work that is still done by hand: *"The odds of anything AI related making money are almost 0%. The odds that AI is about to start flatlining the economy in its current form and work in its current form are almost 100%. To thrive between those two extremes, in my opinion, is acknowledge them and roll them up into your system."* His advice to that friend: learn to build your own tools with the assistant (*"became a vibecode engineer"*), and that *"would maximize your chances of getting out of this."* What it means for the kit:
- Its first job is the hours of your own work that a system could do.
- It teaches you to change it yourself, through the build log and `contribute.py`.
- Its money stays small: the 30% is free, and the 60% fee buys shared hardware. It is not a bet that AI will make anyone rich.

**10. Four knowledge layers, one of each.** Different questions need different tools, and no single one answers them all:
- a **search database** for "find the note that says X" (fast, free, no model);
- a **graph memory** for "how do these documents connect?" (the maintainer uses Cognee);
- a **code map** for "how does this code fit together?" (the maintainer uses Graphify);
- **the wiki** for "what do I think, and what's the story?" (idea 1, Karpathy's LLM Wiki).

Each is cheap at what it's for and expensive or useless at the others. The kit's 30% gives you the wiki and local search; the 60% wires all four together. You can swap in your own tool for any layer, but have something in each. (README, "The grounding architecture".)

If you change the kit, keep the root idea and these ten. Any piece can be rebuilt; they are what stops a second brain from turning into a second job.
