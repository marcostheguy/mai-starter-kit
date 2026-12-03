# Install (about 60 to 90 minutes the first time)

**The one idea:** your computer does the work. It holds the vault, runs the scripts and the Claude chat, and must be switched on (and awake) for anything to run overnight. Your phone is the remote: it reads your notes, captures into the inbox, and can talk to the chat running on the computer. Pick your computer (Mac **or** PC) in sections 1a / 1b. The phone is section 4: it is not an install of the kit.

## Install in pairs
You will install with a buddy; the maintainer pairs you up (`BUDDIES.md` is the table). One person **drives**: it is their computer, and they type. The other **reads the steps aloud** from this page and watches for skipped lines, on a call or side by side. When the first install is done, swap: the reader installs on their own computer and the other reads. Each pair helps the other through the stuck spots, and writes what stopped them in the "Stuck on" column and in their report.

Anything marked **check** was not verified while building the kit: look at it once, and tell the maintainer what you found (`scripts/contribute.py` makes that easy).

## First, GitHub (so you can pull the repo)
Install **git** and the **GitHub CLI (`gh`)** before anything else: the kit lives on GitHub, and these two let you download it.
- `git` is the tool that downloads and tracks a folder of files. `gh` is GitHub's own command-line tool: it signs you in to GitHub once so `git clone` can reach the private kit.
- **API keys, in two lines:** a key is a password for a service (OpenRouter, Groq and so on) that lets your scripts use it. It lives only on your computer (the OS keychain or an environment variable, section 5), never in chat, in a note, or in git.
The steps are in section 1a (Mac) or 1b (Windows), items "Python and Git" and "GitHub CLI". Do those first, then `git clone` the kit, then come back for the rest.

**Fastest way for the rest: let Claude install it.** Once Claude desktop is installed and the kit is cloned, open the kit folder in the Code tab and paste this one line:
`start kit — please install what is missing from docs/INSTALL.md for my computer, one command at a time, and wait for my yes on each.`
Claude checks what you have, runs the installs, and you approve each command. Installing by hand also works.

## 0. Everything to install, in one list
| Thing | What for | Cost | Where |
|---|---|---|---|
| Claude desktop app, with its **Code** tab, on a paid plan (Pro or higher) | the assistant that reads and writes your vault | paid (**check** which plan shows the Code tab) | claude.ai/download |
| Obsidian | opens the vault. Core plugins used: Daily notes and Templates (switch both on in Settings, Core plugins). **No community plugins are needed** | free | obsidian.md |
| Obsidian Sync | the same vault on every device | paid | obsidian.md/sync |
| Python 3.11 or newer | runs the scripts (standard library only: nothing to `pip install`, except one step on Windows, see 1b) | free | python.org |
| Git | updates, snapshots, and sending a report | free | git-scm.com |
| GitHub CLI (`gh`) | only if you use GitHub to send reports (`contribute.py --pr`) and to clone the kit while it is private | free | github.com/cli/cli/releases |
| yt-dlp and ffmpeg | only for the reel reader, which is part of the 60% advanced package (see TIERS.md) | free | brew / winget |
| A free Groq key | the reel reader's transcript (60%), or speech-to-text for a voice chat | free | console.groq.com |
| Optional: a cloud classifier key (OpenRouter or Anthropic) | smarter sorting of your inbox. Off by default (`offline`) | pay per use | openrouter.ai |
| Optional: Todoist, Google Calendar | tasks and times live there, never in the vault | free tiers work | |

Nothing else. The kit itself has no dependencies: if you can run `python3 --version` (Windows: `py -3 --version`), its scripts run. The one exception is the Windows timezone data below.

## 1a. Mac
1. **Claude desktop:** download from claude.ai/download, sign in, open the **Code** tab.
2. **Obsidian:** download from obsidian.md.
3. **Python and Git:** in Terminal run `python3 --version`. If it is missing or older than 3.11, install Python from python.org. Run `git --version`; if it offers to install the developer tools, say yes (or run `xcode-select --install`).
4. **GitHub CLI** (needed to clone the private kit, and to send reports by pull request):
   - Download the macOS `.pkg` from github.com/cli/cli/releases (the newest release, the file ending `macOS_universal.pkg`).
   - The `.pkg` is **unsigned**, so macOS (Gatekeeper) blocks a double-click. Either install it from Terminal: `sudo installer -pkg ~/Downloads/<the file name> -target /` (it asks for your Mac password), or double-click it, then open **System Settings, Privacy & Security**, scroll down and click **Open Anyway**.
   - Check: `gh --version`.
   - Sign in: `gh auth login`. Pick GitHub.com, HTTPS, and "Login with a web browser". **The one-time code is printed in Terminal on the line "First copy your one-time code"**: copy it, press Enter, paste it into the browser page, and approve.
   - (If you already use Homebrew, `brew install gh` does the same without the Gatekeeper step.)
4b. **Timezone data (Windows only, the one pip step):** run `py -3 -m pip install tzdata`. Windows Python has no timezone database of its own; without it the kit falls back to your computer's clock (and prints a warning) instead of your configured timezone. Mac and Linux need nothing.
5. **Reel reader tools (60% advanced package only; skip for the starter kit):** `brew install yt-dlp ffmpeg` (install Homebrew first from brew.sh if you do not have it).
6. **Get the kit:** `gh auth setup-git` then `git clone https://github.com/marcostheguy/mai-starter-kit ~/mai-starter-kit` (the repository is **private for now**: you need to have been invited, and to be signed in with `gh` first). Or unzip the download you were sent into that folder.
7. `cd ~/mai-starter-kit && python3 setup.py` and answer the questions.

## 1b. Windows PC
1. **Claude desktop:** download from claude.ai/download, sign in, open the **Code** tab.
2. **Obsidian:** download from obsidian.md.
3. **Python:** install from python.org and tick **Add python.exe to PATH**. **Git:** install from git-scm.com. In PowerShell, `py -3 --version` should say 3.11 or higher and `git --version` should answer. (Winget also works: `winget install Python.Python.3.12`, `winget install Git.Git`. **check**)
4. **GitHub CLI:** download the Windows `.msi` from github.com/cli/cli/releases and run it (or `winget install GitHub.cli`). Open a **new** PowerShell, `gh --version`, then `gh auth login` (GitHub.com, HTTPS, web browser). The one-time code is printed in PowerShell on the line "First copy your one-time code". **check** on your machine.
5. **Reel reader tools (60% advanced package only; skip for the starter kit):** `winget install yt-dlp.yt-dlp Gyan.FFmpeg` **check**.
6. **Get the kit:** `gh auth setup-git`, then `git clone https://github.com/marcostheguy/mai-starter-kit $env:USERPROFILE\mai-starter-kit` (private for now: you need an invitation). Or unzip what you were sent there.
7. `cd $env:USERPROFILE\mai-starter-kit; py -3 setup.py`. Everywhere below, read `python3` as `py -3`.

## 2. Open the vault (both)
1. Obsidian: **Open folder as vault**, choose the folder `setup.py` created.
2. Claude desktop, Code tab: open **the same folder**. This is the front door (see FRONT-DOOR.md).
3. Type `start`. The assistant reads the rulebook (`CLAUDE.md`) and runs your first morning routine.
4. Try the capture spine: `python3 scripts/inbox_router.py --dry-run`, then without `--dry-run`, then `python3 scripts/review.py page`.
5. The guided first day is `docs/PLAY-THROUGH.md`. Do that next.

## Already have a vault?
You can install the kit into the vault you already use. Setup adds only what is missing; it never changes, moves or overwrites a file of yours.
1. **Back up first:** copy your vault folder somewhere safe (or check that Obsidian Sync's version history is on).
2. **See the list before anything is written:** `python3 setup.py --dry-run` (Windows: `py -3 setup.py --dry-run`), and give your vault's folder when it asks. It lists every file it would add.
3. Run it for real: `python3 setup.py`. It says "existing vault found" and names the files it left alone.
4. **Your own `CLAUDE.md` stays yours.** If you had one, the kit's rules are in `CLAUDE.kit.md`. To turn them on, add the line `@CLAUDE.kit.md` at the top of your `CLAUDE.md` (or type `start kit` and Claude offers to add it, with your yes).
5. The kit's folders (`Inbox/`, `Wiki/`, `People/`, `Ledgers/` and the rest) sit next to yours. If you already keep people notes in another folder, set `[crm] dir` in `config.toml` to it.

## 3. Sync: Obsidian Sync
Buy Obsidian Sync (obsidian.md/sync). On the computer: Settings, Sync, log in, create a remote vault, connect. On every other device, install Obsidian, log in, connect to that remote vault. It works for every mix of Mac, Windows, iPhone and Android. Sync only moves notes: the scripts and routines keep running on the computer.
Keep the private folder (`<vault>-private`, set in `config.toml`) **outside** the vault so cards, chat copies and logs are never synced.

## 4. How to handle iPhone and Android
Phones are not installs of the kit. Two apps, nothing else:
1. **The Claude app** (App Store or Google Play): sign in, and use **Remote Control** to talk to the chat that is running on your computer. In the desktop chat, turn Remote Control on (the assistant can do it when you ask), then open the Claude app and pick that session. **check**: the menu names change between app versions, and Remote Control on Android was not verified. If it is not available to you, the phone still works for capture and reading; you talk to the assistant at the computer.
2. **Obsidian mobile**, with **Obsidian Sync** (section 3): your vault appears on the phone. Capture by adding a note to the vault's `Inbox` folder (iPhone: a share-sheet shortcut or a pinned note; Android: a pinned note or a share target **check**). Obsidian mobile does not run the scripts: the computer sorts the inbox when you run it.
Tasks and times: the Todoist and Google Calendar apps, as usual.
The computer must be on and awake for the phone to reach it.

## 5. Keys (only if you use a cloud classifier, a voice chat or the reel reader)
Keys never go in a file, a note, or the kit folder. Where to get each one (the site names are real; menus change, so **check** what you see):
- **OpenRouter** (one key, many models, pay per use): sign up at openrouter.ai, add a little credit, open your account menu, **Keys**, **Create key**. Copy it once; it is shown once. Put it in your keychain as `openrouter` (below). In `config.toml` set `classifier_provider = "openrouter"` and `key_name = "openrouter"`.
- **Groq** (free tier, fast speech-to-text): sign up at console.groq.com, open **API Keys**, **Create API Key**, copy it. Keychain name `groq`; the reel reader reads it from `[reel] groq_key_name`.
- **OpenCode** (a coding assistant that can use many models; an optional extra): check opencode.ai for its sign-in. It either signs in through its own app or takes the same OpenRouter key. The kit has no OpenCode setting; it needs no kit config.
- **Anthropic** (only if you pick it as classifier): console.anthropic.com, **API keys**.
Store them as follows.
- **Mac:** `security add-generic-password -s groq -a "$USER" -w <your key>` (same for `openrouter`).
- **Windows:** `setx GROQ_API_KEY "<your key>"` (and `OPENROUTER_API_KEY`), then open a new PowerShell window.
- **Anthropic key** (only if you set `classifier_provider = "anthropic"`; setup then writes `key_name = "anthropic"`): Mac `security add-generic-password -s anthropic -a "$USER" -w <your key>`. Windows `setx ANTHROPIC_API_KEY "<your key>"`, then open a new PowerShell window. For OpenRouter the names are `openrouter` and `OPENROUTER_API_KEY`.
- Anywhere: set the environment variable. The names the scripts look for are shown when a key is missing.
Cost is yours: look at a model's price before you pick it. Every cloud call goes through the privacy gate first (docs/TUTORIAL.md, "The privacy gate").

## 6. Overnight and routines
Routines are prompts you run (morning, night, Sunday) or scripts you schedule. The kit does not schedule anything for you.
- Each prompt starts by running `scripts/day_packet.py` (no model, no cost) and reading the one file it writes, in `<vault>-private/packets/`. The assistant runs it for you. To try it: `python3 scripts/day_packet.py morning --dry-run`. The packet never leaves your computer.
- Two options (TUTORIAL section 3b): timer scripts, or Claude routines. Routines often do not fire on their own in practice, so expect to ask for them by hand. Timer scripts: Mac `cron` or launchd. Windows: Task Scheduler. Task Scheduler starts programs in `C:\Windows\System32`, so a relative `scripts\backup.py` is not found. Use the wrapper `scripts\backup.cmd`, which moves into the kit folder first: Action "Start a program", Program/script `C:\full\path\to\mai-starter-kit\scripts\backup.cmd` (Start in: the kit folder). Or give full paths for both: `C:\Windows\py.exe` with arguments `-3 C:\full\path\to\mai-starter-kit\scripts\backup.py` and Start in the kit folder. **check** on your machine.
- The computer must be on and awake: a closed laptop runs nothing. Say what a routine costs in usage before you schedule it.

## 7. Check it worked, and what happens after `git clone`
**What happens after `git clone` (checked on a fresh clone with `tools/cleanroom_test.py`).** After the clone you have a folder of files and nothing else: no install step runs by itself, and nothing is scheduled.
1. **You run `python3 setup.py`** (Windows: `py -3 setup.py`) from inside the kit folder. It asks seven questions, then does exactly two things: writes `config.toml` next to it, and builds your vault from `vault-template/` (about 20 files, plus the `Inbox/_processed`, `Inbox/_dropped`, `Review` and `Routed` folders). It never overwrites a file that exists, so running it again is safe. It does not touch Obsidian, the Claude app, your keys or your task apps.
2. **The private folder** (`<vault>-private`) does not exist yet. Each script creates it the first time it needs it (cards, packets, usage log, chat copies). Nothing to do.
3. **You open the vault by hand**: Obsidian (Open folder as vault), then the Claude desktop app, Code tab, same folder, then type `start`.
4. **You install by hand, one by one (or ask Claude to do it, see the one-line paste near the top)**: Claude desktop, Obsidian, Python, Git (section 0 lists them). Only if you want those features: GitHub CLI (`gh`), yt-dlp and ffmpeg (reel reader), a Groq key, a classifier key, Obsidian Sync, the phone apps. The kit itself needs no `pip install` (Windows only: `py -3 -m pip install tzdata`, step 4b in section 1b).
5. **What runs with no setup beyond step 1** (offline, free): `inbox_router.py`, `review.py`, `crm.py`, `day_packet.py`, `usage_report.py`, `backup.py`, `storage_check.py`, `privacy_check.py`, `contribute.py`. **What needs something you installed or a key:** `reel_reader.py` (yt-dlp, ffmpeg, a Groq key), a cloud classifier (a key, and you switch it on in `config.toml`), `contribute.py --pr` (`gh`).

`python3 tools/cleanroom_test.py` copies the kit to a temp folder and tests it end to end. `python3 -m unittest discover tests` runs the unit tests.

## Troubleshooting
- `config problem: No config`: run `python3 setup.py`.
- `module 'x' is off`: set it to `true` under `[modules]` in `config.toml`.
- A script says a tool is missing (yt-dlp, ffmpeg): install it with your package manager (brew on Mac, winget on Windows) **check**.
- `gh: command not found` right after installing: close and reopen the terminal.
- `git clone` says repository not found: you are not signed in as the invited account, or not invited yet. Run `gh auth status`.


## How often each piece runs
Nothing is scheduled by default. The kit does not run in the background.

| Piece | When it runs |
|---|---|
| Usage log | every time a kit script makes a model call (one line, no text) |
| Build log (`build_log.py`, automatic) | every time you run any kit script, plus `contribute.py` (checks names and fingerprints only) |
| Chat copy (`chat_copy.py`) | only when you run it, or when you set a timer (TUTORIAL 3b) |
| Chat audit (`chat_audit.py`) | only when you run it, or on a timer |
| Schedules (`schedules.py status`) | only when you run it; it reads, never schedules (TUTORIAL 3c turns each schedule on, one at a time) |
| Contribute (`contribute.py`) | only when you run it; nothing is sent without your typed yes |

## 7. Claude Code hook (knows where your Claude Code work went)

The hook writes a routing card for every Claude Code tool call, prompt and session event — names and counts only, never text. It runs as a Claude Code hook, not a schedule.

1. Run `python3 scripts/know_report.py hook`. It prints a JSON block with seven hook entries.
2. Merge the block into `~/.claude/settings.json` (create the file if it does not exist): each event under `"hooks"` holds a list. If an event is already there (another tool's hook), add the new group to its list instead of replacing it.
3. To turn the hook off: `touch <private_dir>/know/OFF` (the config is read at hook start; delete the OFF file to turn it back on).
4. Backfill old chats: `python3 scripts/know_backfill.py` (writes cards in `know/backfill/`, never the live folder).
5. Include backfill cards in the day report: `python3 scripts/know_report.py day --with-backfill`.
