#!/usr/bin/env python3
"""BC-Brain step 2 — Obsidian vault.

Write one Markdown note per AL object from the context packs (step 1). Each note
carries YAML frontmatter, the LLM description (step 3, if present), and the
object's resolved graph neighbourhood as `[[wikilinks]]` — open the folder as an
Obsidian vault to browse and graph it.

Notes are grounded in the engine's resolved edges, so the connections are real.
The description is injected between the `<!-- bcbrain:description -->` markers if
`descriptions.json` (step 3) exists; otherwise a placeholder sits there and the
note is still fully navigable.

Usage:
  python vault.py <packs.json> <vault_dir> [descriptions.json]
"""
from __future__ import annotations

import json
import os
import re
import sys


def safe_name(label: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|#^\[\]]', "", label).strip()
    return cleaned or "unnamed"


def render(pack: dict, description: str | None) -> str:
    L: list[str] = []
    L += [
        "---",
        f'object: "{pack["object"]}"',
        f'type: "{pack.get("object_type")}"',
        f'app: "{pack.get("app")}"',
        f'source_file: "{pack.get("source_file", "")}"',
        "tags: [bcbrain, al/" + str(pack.get("object_type", "object")).lower() + "]",
        "---",
        "",
        f'# {pack["object"]}',
        "",
        "<!-- bcbrain:description -->",
        description.strip() if description else "_(no description generated yet — run step 3)_",
        "<!-- /bcbrain:description -->",
        "",
    ]
    rtns = pack.get("routines", [])
    if rtns:
        L.append(f"## Routines ({len(rtns)})")
        for r in rtns:
            L.append(f"- `{r['name']}` — {r.get('kind', '')}")
        L.append("")

    def link_lines(title: str, triples, other_idx: int):
        rows = triples or []
        if not rows:
            return
        L.append(f"## {title} ({len(rows)})")
        for row in rows[:200]:
            rel, other = row[0], row[other_idx]
            app = row[2] if len(row) > 2 else ""
            L.append(f"- `{rel}` {other}" + (f"  _({app})_" if app else ""))
        if len(rows) > 200:
            L.append(f"- … +{len(rows) - 200} more")
        L.append("")

    link_lines("Calls", pack.get("calls"), 1)
    link_lines("Called by", pack.get("called_by"), 1)

    ev_pub = pack.get("publishes_events", [])
    if ev_pub:
        L.append(f"## Publishes events ({len(ev_pub)})")
        L += [f"- {e}" for e in ev_pub[:100]]
        L.append("")
    ev_sub = pack.get("reacts_to_events", [])
    if ev_sub:
        L.append(f"## Reacts to events ({len(ev_sub)})")
        L += [f"- {e[0]}" + (f"  _({e[1]})_" if len(e) > 1 and e[1] else "") for e in ev_sub[:100]]
        L.append("")

    related = pack.get("related_objects", [])
    if related:
        L.append(f"## Related objects ({len(related)})")
        for other in related:
            L.append(f"- [[{safe_name(other)}]]")
        L.append("")

    return "\n".join(L)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    packs = json.load(open(sys.argv[1], encoding="utf-8"))
    vault_dir = sys.argv[2]
    descriptions = {}
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        descriptions = json.load(open(sys.argv[3], encoding="utf-8"))

    os.makedirs(vault_dir, exist_ok=True)
    # Deduplicate filenames deterministically.
    seen: dict[str, int] = {}
    written = 0
    for oid, pack in packs.items():
        base = safe_name(pack["object"])
        if base in seen:
            seen[base] += 1
            fname = f"{base}_{seen[base]}"
        else:
            seen[base] = 0
            fname = base
        note = render(pack, descriptions.get(oid))
        open(os.path.join(vault_dir, fname + ".md"), "w", encoding="utf-8").write(note)
        written += 1

    desc_n = sum(1 for oid in packs if oid in descriptions)
    print(f"vault: {written} notes -> {vault_dir}  ({desc_n} with LLM descriptions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
