#!/usr/bin/env python3
"""BC-Brain step 3 — grounded LLM descriptions (Claude Batch API).

For each AL object, feed its context pack (step 1) to Claude and get a short,
GROUNDED natural-language description — what the object is, its responsibility,
and its key integrations — constrained to the resolved facts, no guessing. Uses
the Message Batches API (async, 50% cheaper, up to 100k requests/batch), which is
the right tool for a whole-program run (~11.7k objects).

Incremental: skips objects whose pack hash is unchanged since the last run
(compares `manifest.json` from step 1 against the previous
`descriptions_manifest.json`), so re-describing after an edit only pays for the
objects that actually changed.

Requires credentials: `ANTHROPIC_API_KEY`, or an `ant auth login` profile (a bare
`anthropic.Anthropic()` picks it up). No key here → this is the step you run.

Usage:
  python describe.py <packs.json> <outdir> [--model claude-opus-4-8] [--limit N]
  #   outdir must contain manifest.json (from step 1)
  #   writes: descriptions.json  { objectId: text }
  #           descriptions_manifest.json  { objectId: packHash }
"""
from __future__ import annotations

import json
import os
import sys
import time

SYSTEM = (
    "You write concise reference descriptions of Microsoft Dynamics 365 Business "
    "Central AL objects for developers and coding agents. You are given FACTS "
    "extracted by a precise whole-program call-graph analyzer: the object's "
    "identity, its routines, what it calls, what calls it, and its event wiring. "
    "Write 2-4 sentences: what the object is, its responsibility, and its key "
    "integration points. Ground every claim in the provided facts — do NOT invent "
    "behavior, fields, or callers that are not listed. Prefer naming the concrete "
    "objects/events it connects to. No preamble; output only the description."
)


def render_pack(p: dict) -> str:
    lines = [
        f"Object: {p['object']}  (type: {p.get('object_type')}, app: {p.get('app')})",
        f"Routines ({p['counts']['routines']}): "
        + ", ".join(r["name"] for r in p.get("routines", [])[:40]),
    ]
    if p.get("calls"):
        lines.append("Calls: " + ", ".join(f"{r[0]} {r[1]}" for r in p["calls"][:40]))
    if p.get("called_by"):
        lines.append("Called by: " + ", ".join(f"{r[1]}" for r in p["called_by"][:40]))
    if p.get("reacts_to_events"):
        lines.append("Reacts to events: " + ", ".join(e[0] for e in p["reacts_to_events"][:30]))
    if p.get("publishes_events"):
        lines.append("Publishes events: " + ", ".join(p["publishes_events"][:30]))
    return "\n".join(lines)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    packs = json.load(open(sys.argv[1], encoding="utf-8"))
    outdir = sys.argv[2]
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "claude-opus-4-8"
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None

    manifest = json.load(open(os.path.join(outdir, "manifest.json"), encoding="utf-8"))
    prev_manifest_path = os.path.join(outdir, "descriptions_manifest.json")
    prev_manifest = json.load(open(prev_manifest_path, encoding="utf-8")) if os.path.exists(prev_manifest_path) else {}
    desc_path = os.path.join(outdir, "descriptions.json")
    descriptions = json.load(open(desc_path, encoding="utf-8")) if os.path.exists(desc_path) else {}

    # Incremental: only objects whose pack hash changed (or never described).
    todo = [oid for oid in packs
            if manifest.get(oid) != prev_manifest.get(oid) or oid not in descriptions]
    if limit:
        todo = todo[:limit]
    print(f"objects: {len(packs)} | to (re)describe: {len(todo)} | model: {model}")
    if not todo:
        print("nothing changed — descriptions.json is up to date.")
        return 0

    # --dry-run: materialize the exact Batch requests as JSONL + show a sample,
    # WITHOUT calling the API (no credentials needed). Inspect before spending.
    if "--dry-run" in sys.argv:
        jsonl_path = os.path.join(outdir, "descriptions_batch.jsonl")
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for i, oid in enumerate(todo):
                req = {
                    "custom_id": str(i),
                    "params": {
                        "model": model,
                        "max_tokens": 400,
                        "system": SYSTEM,
                        "messages": [{"role": "user", "content": render_pack(packs[oid])}],
                    },
                }
                f.write(json.dumps(req, ensure_ascii=False) + "\n")
        print(f"[dry-run] wrote {len(todo)} batch requests -> {jsonl_path}")
        print("\n--- sample prompt (first object) ---")
        print(render_pack(packs[todo[0]]))
        return 0

    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or `ant auth login` profile

    # Batches cap at 100k requests; chunk to be safe.
    CHUNK = 90_000
    for start in range(0, len(todo), CHUNK):
        chunk = todo[start:start + CHUNK]
        requests = [
            Request(
                custom_id=str(i + start),
                params=MessageCreateParamsNonStreaming(
                    model=model,
                    max_tokens=400,
                    system=SYSTEM,
                    messages=[{"role": "user", "content": render_pack(packs[oid])}],
                ),
            )
            for i, oid in enumerate(chunk)
        ]
        batch = client.messages.batches.create(requests=requests)
        print(f"  submitted batch {batch.id} ({len(chunk)} objects); polling…")
        while True:
            b = client.messages.batches.retrieve(batch.id)
            if b.processing_status == "ended":
                break
            time.sleep(30)
        for r in client.messages.batches.results(batch.id):
            oid = chunk[int(r.custom_id)]
            if r.result.type == "succeeded":
                text = next((blk.text for blk in r.result.message.content if blk.type == "text"), "")
                descriptions[oid] = text.strip()
                prev_manifest[oid] = manifest[oid]
        # persist after each chunk (resumable)
        json.dump(descriptions, open(desc_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        json.dump(prev_manifest, open(prev_manifest_path, "w", encoding="utf-8"), indent=2)

    print(f"descriptions: {len(descriptions)} total -> {desc_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
