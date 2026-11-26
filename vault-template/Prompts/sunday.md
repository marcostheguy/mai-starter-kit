# Sunday reset

0. **Read the packet first.** Run `python3 scripts/day_packet.py sunday` (Windows: `py -3`) and read the file it prints: the last 7 daily notes (cut short), `AREAS.md`, `NOW.md`, open ledger rows, Inbox file names, people due, cards waiting. Open a full daily note only when a line there needs it. If the script cannot run, say so, then read those files yourself.
1. Review the week from the daily notes: seven lines. Ask my reflection questions one at a time.
2. Set status in `AREAS.md` (HOT / WARM / MAINT / FROZEN); pick one weekly win; rewrite `NOW.md`.
3. Tidy the ledgers. `LEDGER.md` is where new rows land: move each open row to its area's ledger in `Ledgers/` (by its `#area` tag, or ask me which area). In each area ledger: finished rows to Done, the rest in date order, list rows past their date. An area with no open rows: say so in one line.
4. Run lint (see CLAUDE.md). Report, fix only the mechanical issues.
5. Back up: `python3 scripts/backup.py`. Check storage: `python3 scripts/storage_check.py`.
6. Which area got no attention this week? Ask me one question about it.
