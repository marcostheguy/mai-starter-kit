---
origin: ai
status: draft
---
# People

One note per person you want to stay in touch with. Made and kept by `python3 "{{KIT}}/scripts/crm.py"` (Windows: `py -3 "{{KIT}}/scripts/crm.py"`) and by the assistant.

Each person note has a few fields at the top: `tier` (1 closest, 3 lighter), `last_contact`, `cadence_days` (how often you want to be in touch), `next_action`, `channel`. Below it a short "Interactions" list: one line per time you were in touch.

Keep it light: what you did together, what they care about, what to ask next time. **Only what you would be fine with them reading.** No health, money or other private details about them: this is a memory aid, not a file on someone.

Commands: `crm.py add "Name"` · `crm.py touch "Name" "what happened"` · `crm.py due` (who is overdue) · `crm.py list`.
