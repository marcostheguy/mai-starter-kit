# Morning routine

Run in this order. Keep it to one screen.
0. **Read the packet first.** Run `python3 scripts/day_packet.py morning` (Windows: `py -3`) and read the file it prints. It already holds yesterday's and today's daily notes, `NOW.md`, the open ledger rows, the Inbox file names, people due and cards waiting. Open any other file only when the packet is not enough. If the script cannot run, say so, then read those files yourself.
1. Clock and date. Pull today's calendar and today's tasks fresh (tell me if a connector is missing instead of guessing).
2. **Yesterday**: what got done (from the daily note, tasks done, the log). **Today**: Must 1-3, Should 2-4, and what is NOT today. **Tomorrow**: what is already planned.
3. Events in the next 7 days and anything with a hard deadline (a deadline beats priority).
4. `LEDGER.md`: remind me of 1-3 open rows.
5. One line on sleep and energy, only as a tally with dates ("3 of the last 7 days"), never a streak.
6. One question about yesterday so I can add what the record missed.
Write the result to `Daily/` as `brief YYYY-MM-DD.md` (never overwrite: if it exists, add a "Refreshed HH:MM" block at the top).
