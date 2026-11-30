# Sending your notes back (the backend for 10 to 12 people)

The kit improves from what the people using it find. `scripts/contribute.py` makes that easy and safe. It sends **nothing** by itself.

## Why this exists: the usage policy
Using the kit comes with one ask: send back what you learn. Every person who uses it finds fixes and better ways of doing things, and each of those costs time and tokens to find. `contribute.py` turns them into a scrubbed report. The maintainer runs what you send in a sandbox (a copy of the kit, never anyone's real vault), tests it, and merges whatever is useful for everyone into the next build. So the group **crowdsources the building**, and by proxy **the token cost**: a fix one person paid for is paid for once, for everyone. In the 60% tier, contributing earnestly is also how you skip paying for the hardware (`TIERS.md`).

## When to run it
- **After your first week**, even if you changed nothing: what confused you is the most useful part.
- **Then once a week**, or **after any change worth sharing**: a prompt that works better, a script you fixed, a module you added, a step in the docs that was wrong.
- It takes about 5 minutes, and nothing leaves your computer until you send the file or type yes to a pull request.

## What the report holds
The report is a **distillation of your own logs**, not a dump of your work: usage totals, build log entries and chat audit counts, scrubbed, plus your notes. **"Your notes" means exactly three answers that you type:** what you changed, what confused you, and what worked. Nothing else is read from you or your chats.
- Your three answers (what you changed, what confused you, what worked), in your words.
- Counts only: kit version, which modules are on, number of cards, cards waiting, people notes, privacy blocks, your operating system.
- **Model usage**, as totals only: how many model calls, tokens and cost (when your provider reports it), by day, provider, model and purpose. It comes from `<vault>-private/usage/log.jsonl`, which the kit writes on every model call. That log holds the time, provider, model, tier, token counts, cost and a short purpose such as `classify`. It never holds what you sent or what came back. See it yourself any time: `python3 scripts/usage_report.py` (add `--days 7`).
- **Build log**: the dated entries from `<vault>-private/build log/log.jsonl`: which kit files you changed, scripts or tools you added to the kit, and any one-line reasons you added with `python3 scripts/build_log.py why "..."`. The log also records, on your machine only, your prompt and template edits, new Claude skills, MCP server names and git repos (folder name and latest commit id) under `[build_log] repo_roots`; **the report carries only the counts of those, never their names**. Names and dates only, never what is inside a file. The log writes itself: every kit script run checks for changes, so you never have to remember it. Read it any time: `python3 scripts/build_log.py show`.
- **Chat audit**: counts only, from `python3 scripts/chat_audit.py`: chats per day, turns, asks spotted, how many look routed. It reads the copies `chat_copy.py` keeps on your computer. It never uploads and never includes a line of any chat. With `--model` it adds a mood line per day from a model on your own computer, which stays in your private folder and is not part of the report.
- **What I changed**, as file names only: which kit files differ from the version you were sent (compared with `kit-manifest.json`, so it works with a git clone or an unzipped copy), and which files in your vault's `Prompts/` and `Templates/` you edited or added. Never the contents of any file. A file named after a person is scrubbed like any other text; rename it first if that matters.
- Secrets are scrubbed too: API key shapes (`sk-...`, `sk-or-...`, `ghp_...`, `github_pat_...`, `AKIA...`), long random strings, and anything typed as `password: ...`, `token: ...` or `api key: ...`.
- A random id so your reports group together: no name.

## What is removed before you see it
Your name, your home folder and vault paths, email addresses, phone numbers, street addresses, birth dates, ID numbers, your own never-send words, and the names of everyone in your `People/` folder. If anything health-related is still in the text, the script **refuses** and writes nothing: take it out and run again. You read the final report on screen before anything else happens.

## Path 1: no GitHub (works for everyone)
`python3 scripts/contribute.py` (Windows: `py -3 scripts\contribute.py`; or add `--note "text"` or `--note-file notes.md`). It prints the report and writes a file in `<vault>-private/contribute/`. Send that file to the person who gave you the kit, by email or message.

## Path 2: with GitHub
You need `gh` installed and signed in (`gh auth login`; see INSTALL.md) and a clone of the kit made with `git clone` (not an unzipped download).
`python3 scripts/contribute.py --pr` writes the same report, then asks you to **type yes**, then: makes a branch `contrib/<report name>`, adds the report as `contributions/<report name>`, pushes it (to the kit's repository if you have access, otherwise to your own fork), and opens a pull request. It never touches your other work and returns you to the branch you were on. If anything fails it says so and the file is still there to send by hand (Path 1).

## Commit what you changed, so it can come back
If you improved something in the kit (a script, a prompt, a doc), commit it in your clone: `git add -A`, then `git commit -m "what I changed"`. `contribute.py` warns you when the kit folder has changes that are not committed yet. Committed changes can flow back as a pull request (Path 2). **Never come back:** `config.toml` and anything with your keys or personal settings. It is gitignored, so `git add -A` skips it, and a pull request must not include it.

## How a contribution is judged
Every change that comes back goes through the same steps, and the maintainer picks:
1. **Tests and the clean-room test pass** (`python3 -m unittest discover tests` and `python3 tools/cleanroom_test.py`), and `tools/scrub.py` finds nothing personal.
2. **Two reviews:** Codex and DeepSeek each read the change. Anything marked must-fix is fixed first; the rest is listed.
3. **A sandbox try:** the change runs on a copy of the kit, not on anyone's real vault.
4. **A rating on the kit maintainer's scale, "5 + z"**, against the kit's features so far (one point per standard deviation: 5 is an average feature, 6 is top 16%, 7 is top 2%). It is written like `6.0 (+1σ)`, with the group named ("features of this kit").
5. **The cold-reader test:** what does someone going in cold get from this change? If it isn't clear in one line, the change isn't done yet.
6. **The maintainer picks.** A good rating is not a promise to merge; a low one comes with the reason.
Config files with keys or personal settings never come back.

## For the maintainer
Reports arrive as pull requests or files. Each is one markdown file with fixed headings; `contributions/` collects the merged ones. Read them for what confused people (first), then what they changed (candidates for the next version), then the counts (is anything unused?).
