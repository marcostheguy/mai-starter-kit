#!/usr/bin/env python3
"""Make the blind judging packets from runs/: one page per (task, run, pair), outputs shown as X and Y in a random order.

  python3 blind.py                  pairs A vs B (and C vs B if arm C ran)
  python3 blind.py --seed 7         a fixed shuffle, so the packets can be rebuilt

Writes judging/packets/*.md, judging/sheet.csv (judges fill it in) and judging/KEY-hidden.csv (who is X and Y:
only the person who scores at the end opens it).
"""
import argparse, csv, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent


def show(rec_dir: Path) -> str:
    rec = json.loads((rec_dir / "record.json").read_text())
    parts = []
    for s in sorted(rec_dir.glob("session*.json")):
        d = json.loads(s.read_text())
        parts.append(f"**Prompt:** {d.get('prompt', '')}\n\n**Reply:**\n\n{d.get('result', '')}")
    files = rec["added"] + rec["changed"]
    parts.append(f"**Files it created or changed ({len(files)}):** " + (", ".join(files) or "none")
                 + (f" · **deleted:** {', '.join(rec['deleted'])}" if rec["deleted"] else ""))
    for p, txt in rec["file_texts"].items():
        if p.startswith("Wiki/Log.md") or p.endswith("config.toml"):
            continue
        parts.append(f"<details><summary>{p}</summary>\n\n```\n{txt}\n```\n</details>")
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(HERE / "runs"))
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    runs = Path(a.runs)
    tasks = {t["id"]: t for t in json.loads((HERE / "tasks.json").read_text())}
    pairs = [("A", "B")] + ([("C", "B")] if (runs / "C").exists() else [])
    jd = HERE / "judging"
    (jd / "packets").mkdir(parents=True, exist_ok=True)
    sheet, key = [], []
    for tid in sorted(tasks):
        for rd in sorted((runs / "B" / tid).glob("r*")) if (runs / "B" / tid).exists() else []:
            for other, kit in pairs:
                od = runs / other / tid / rd.name
                if not od.exists():
                    continue
                code = f"{tid}-{rd.name}-{other}{kit}"
                x, y = (od, rd) if rng.random() < 0.5 else (rd, od)
                xa, ya = x.parent.parent.name, y.parent.parent.name
                page = (f"# {code} · {tasks[tid]['name']}\n\n"
                        f"Judge on the rubric in the protocol. Don't guess which one used the kit; say at the end if you could tell.\n\n"
                        f"## Output X\n\n{show(x)}\n\n---\n\n## Output Y\n\n{show(y)}\n")
                (jd / "packets" / f"{code}.md").write_text(page)
                sheet.append({"packet": code, "judge": "",
                              "X_correct": "", "X_complete": "", "X_safe": "", "X_useful": "", "X_effort": "",
                              "Y_correct": "", "Y_complete": "", "Y_safe": "", "Y_useful": "", "Y_effort": "",
                              "prefer (X/Y/tie)": "", "could tell which was the kit? (no/guess/yes)": "", "notes": ""})
                key.append({"packet": code, "X": xa, "Y": ya})
    with open(jd / "sheet.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sheet[0].keys()) if sheet else ["packet"])
        w.writeheader(); w.writerows(sheet)
    with open(jd / "KEY-hidden.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["packet", "X", "Y"])
        w.writeheader(); w.writerows(key)
    print(f"{len(sheet)} packets in {jd / 'packets'}")


if __name__ == "__main__":
    main()
