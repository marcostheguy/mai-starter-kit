# Morning routine

The brief opens your day. Run it in this order. Keep each section to a few lines, and leave out any section that has nothing in it.

0. **Read the packet first.** Run `python3 "{{KIT}}/scripts/day_packet.py" morning` (Windows: `py -3`) and read the file it prints. It already holds yesterday's and today's daily notes, `NOW.md`, the open ledger rows, the Inbox file names, people due and cards waiting. Open any other file only when the packet is not enough. If the script cannot run, say so, then read those files yourself.
1. **Clock and date.** Pull today's calendar and today's tasks fresh (tell me if a connector is missing instead of guessing). If today's brief already exists, refresh it instead of rewriting it: strike what has passed, flag what moved.

**The brief, in this order:**

2. **Focus line**: the "Wanted" line under "Focus line" in `NOW.md`, word for word. If it is still blank, write "(no focus line yet)" and leave the asking to the Sunday reset.
3. **This week**: the week's theme or one win from `NOW.md`, in one line.
4. **⚠ Expiring**: only when there is something. Anything where money or a chance is lost if it is not done in the next 72 hours (a gift card, an application deadline, a refund window), with the last day.
5. **Yesterday**: what got done (the daily note, tasks done, the log). **Slipped yesterday**: what was planned and did not happen, and where each item goes now (a date, a slot, or dropped).
6. **Signal today, 3 to 5 items**: the few things that move something that matters, from today's tasks, the calendar and 1-3 open `LEDGER.md` rows. Each gets its first action and how many minutes it takes ("open the form, 10 min"). Anything with a hard date in the next 7 days goes in here, whatever its priority. Then **waiting on others**: who owes me what, and for how many days (suggest a nudge once it passes a week). Then one line of **noise, not today**.
7. **Today**: the calendar from now on, then the ladder:
   - **Floor**: the minimum that makes the day count, even on a bad day.
   - **Good day**: what a normal good day gets done.
   - **Ceiling**: only after the good day is done.
   - When they fit, add a **work spot** (where to work today, if a change of place would help) and a **feeler** (one small, no-stakes reach-out to someone).
8. **Your own tasks**: what you, the assistant, owe me today. Do them today, or say why not. Don't wait to be asked.
9. **Coming up, prep status**: each real event in the next 3 weeks (a talk, a trip, a meeting with a stake) as ready, not started, or no owner. Every such event gets two prep checkpoints: a week out and two days out.
10. **Tomorrow**: what is already planned.
11. **The week conveyor belt**: how much of the day belongs to this week and how much to next week, sliding by weekday (Mon 90/10, Wed 75/25, Fri 60/40, Sun 25/75), so next week leaks in as Sunday nears.
12. **Sleep and state**: tallies with dates ("3 of the last 7 days"), never a streak. A day with no record is "not recorded", never a zero.
13. **Deadlines in the next 7 days**: the full list, with dates (the ones that need work today are already in the signal list).
14. **Loop health**, one line: did last night's routine and this morning's run, and is anything stuck.

**Then the debrief, in the chat, after the brief:**
- Three lines: **Yesterday, what got done** · **Today, what should happen** · **Tomorrow, what's planned**.
- One question about yesterday, so I can add what the record missed.

Write the brief to `Daily/` as `brief YYYY-MM-DD.md`. Its first line says the time it was written. Never overwrite: if it exists, add a "Refreshed HH:MM" block at the top.
