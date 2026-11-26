# Play-through: your first day, step by step

(Or type `start kit` in the Claude desktop app, Code tab, opened on this folder: Claude walks you through these steps.)

Follow this in order, with the kit installed (`INSTALL.md`) and the vault open in Obsidian and in the Claude desktop app (Code tab). Each step says what you do, what you should see, and what to tell the maintainer if you do not. About 45 minutes. **Narrate out loud as you go** (or write down) every point where you hesitate: that is the data this walk is for.

Before you start, write down the time and your computer (Mac or PC), and **one line: what do you think this kit does?** You will answer it again at the end. Every "Expect" below is what should happen; if it does not, stop and note the exact words on the screen.

## Step 1: setup (5 min)
Do: in a terminal, in the kit folder, `python3 setup.py` (Windows: `py -3 setup.py`). Answer the questions, or press Enter for the defaults.
Expect: a line "wrote config.toml", a line "vault ...: N files created", and a "Next:" line.
Look at: did every question make sense? Did you know what to put for "areas" (every area that matters to you; each gets its own ledger) and "goals"?

## Step 2: look around the vault (3 min)
Do: in Obsidian choose **Open folder as vault** and pick the folder from step 1.
Expect: `CLAUDE.md`, `NOW.md`, `AREAS.md`, `LEDGER.md`, and folders `Inbox`, `People`, `Prompts`, `Wiki`.
Look at: which folder would you have guessed was which? What did you not understand?

## Step 3: open the assistant (3 min)
Do: in the Claude desktop app open the **Code** tab, open the **same folder**, and type `start`.
Expect: it reads `CLAUDE.md`, checks the clock, and writes you a morning brief (a brand-new vault is mostly empty, so it will be short). It should end with one question.
If it asks you for something before doing anything, note exactly what.

## Step 4: capture three things (5 min)
Do: in `Inbox/`, make three small notes: one task ("call the bank tomorrow"), one idea ("a podcast about local history"), one nonsense line ("zzz"). One file each, `.md` or `.txt`.
Expect: three files in Inbox.

## Step 5: sort them (5 min)
Do: `python3 scripts/inbox_router.py --dry-run`, read it, then `python3 scripts/inbox_router.py`.
Expect: one line per capture with a kind, a route, a confidence and "routed" or "needs_review". The task probably routes; the others probably wait. The routed ones move to `Inbox/_processed`.
Look at: do you understand what "confidence" means? Was the route what you expected?

## Step 6: answer the review page (5 min)
Do: `python3 scripts/review.py page`, open the page it names in `Review/`, then tell the assistant in chat what you want: for example `ok 1; drop 2`. The assistant runs the apply step for you (or you run `python3 scripts/review.py apply "ok 1; drop 2" --apply`).
Expect: dropped items move to `Inbox/_dropped` and nothing is deleted.
Look at: was the review page clear? Did you try to answer in a way it did not understand?

## Step 7: add a person (3 min)
Do: `python3 scripts/crm.py add "Someone You Know" --tier 1 --cadence 14`, then `python3 scripts/crm.py touch "Someone You Know" "had a call"`, then `python3 scripts/crm.py due`.
Expect: a note in `People/`; the due list is empty because you just made contact. Change `last_contact` in the note to a date a month ago and run `due` again: it shows them as overdue.

## Step 8: try the privacy gate (3 min)
Do: make a file with the line `Call 416-555-0199 about the diagnosis` and run `python3 scripts/privacy_check.py thatfile.md`.
Expect: it lists a "contact" and a "health" finding with counts and says it would be BLOCKED. It never prints the words it found.
Look at: was that what you expected a privacy check to do? What would you want it to catch that it did not?

## Step 9: the night routine (5 min)
Do: in the chat type `night`. (It does not start on its own; you ask. Routines on a timer are optional: TUTORIAL section 3b.)
Expect: the assistant asks about your day, files your answers as your words, writes a summary, shows tomorrow, and stops.
Look at: did it put words in your mouth anywhere? That should not happen: your words are yours.

## Step 10: your chats are copied, locally (2 min)
Do: `python3 scripts/chat_copy.py`, then look in `<vault>-private/chat_copy/readable/`.
Expect: markdown copies of your chats, on your own computer only.

## Step 11: send the maintainer your notes (5 min)
Do: run `python3 scripts/contribute.py` by hand (nothing runs it for you) and answer the three questions with what you wrote down while narrating. Read the report it prints. Then either send the file it names, or (if you use GitHub) re-run with `--pr`.
Expect: nothing leaves your computer until you do that last step.

## Step 12: the payoff, tomorrow morning (5 min)
Do: tomorrow, open a new chat in the vault and type `start`.
Expect: a short plan for the day that already knows your captures, your open ledger rows and who is due a call. Nothing to set up first.
Look at: did it tell you something useful you would not have planned on your own? That is the point of the whole kit.

## Done
Answer the line from the start again: what does this kit do? Then total time, and the three moments you were most confused: that is the report (step 11 sends it). Thank you.
