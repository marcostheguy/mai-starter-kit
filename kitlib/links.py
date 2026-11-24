"""Wikilink checker: [[Note]] / [[Note|alias]] / [[Note#heading]] must name a .md file somewhere in the vault."""
import pathlib
import re

WIKILINK = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")


def check(vault):
    vault = pathlib.Path(vault)
    names = {p.stem.lower() for p in vault.rglob("*.md")}
    names |= {p.name.lower() for p in vault.rglob("*") if p.is_file()}
    broken = []
    for f in vault.rglob("*.md"):
        if ".obsidian" in f.parts:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.S)   # ignore code
        for m in WIKILINK.finditer(text):
            tgt = m.group(1).strip().lower()
            if tgt.split("/")[-1] not in names:
                broken.append((str(f.relative_to(vault)), m.group(1).strip()))
    return broken
