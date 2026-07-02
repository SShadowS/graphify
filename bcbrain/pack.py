#!/usr/bin/env python3
"""BC-Brain step 1 — context packs.

Turn an AL call-graph export (`aldump --graphify-export <ws>` node-link JSON)
into one grounded *context pack* per AL object. A pack is everything an LLM (or a
human) needs to describe that object WITHOUT guessing: its identity, its
routines, and its resolved graph neighbourhood (who it calls, who calls it, what
events it publishes / reacts to). The edges come from the engine's precise
resolver, so the grounding is real, not inferred from names.

Output:
  packs.json      { objectId: pack, ... }
  manifest.json   { objectId: sha256(pack) }   # incremental key for later steps

The manifest lets the description + embedding steps re-process only the objects
whose pack actually changed between runs (pairs with `aldump
--graphify-export-fragments`' own manifest).

Usage:
  python pack.py <export.json> <outdir> [--app <app-slug>]
    --app  restrict to objects in one app (e.g. continia-document-output);
           omit for the whole program.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict


def owning_object(node_id: str) -> str | None:
    """The `al:obj:` id that owns a node/edge-source id (mirrors the Rust
    exporter's partition). None for builtin/external/dynamic/unresolved."""
    if node_id.startswith("al:obj:"):
        return node_id
    if node_id.startswith("al:rtn:"):
        return "al:obj:" + node_id[len("al:rtn:"):].split("#", 1)[0]
    return None


def build_packs(doc: dict, app: str | None = None) -> dict:
    nodes = {n["id"]: n for n in doc["nodes"]}
    objects = {n["id"]: n for n in doc["nodes"] if n.get("al_kind") == "object"}
    routines_by_obj: dict[str, list] = defaultdict(list)
    for n in doc["nodes"]:
        if n.get("al_kind") == "routine":
            o = owning_object(n["id"])
            if o:
                routines_by_obj[o].append(n)

    # Out-edges keyed by owning object of the source; in-edges by owning object
    # of the target. `contains` is structural — skip it here.
    out_by_obj: dict[str, list] = defaultdict(list)
    in_by_obj: dict[str, list] = defaultdict(list)
    for e in doc["edges"]:
        if e["relation"] == "contains":
            continue
        so = owning_object(e["source"])
        to = owning_object(e["target"])
        if so:
            out_by_obj[so].append(e)
        if to and to != so:
            in_by_obj[to].append(e)

    def label(nid: str) -> str:
        return nodes.get(nid, {}).get("label", nid)

    def app_of(nid: str) -> str:
        o = owning_object(nid)
        return objects.get(o, {}).get("al_app", "") if o else ""

    def obj_label(nid: str) -> str | None:
        """The OBJECT label owning a node id — for object→object wikilinks."""
        o = owning_object(nid)
        return objects[o].get("label") if o and o in objects else None

    packs: dict[str, dict] = {}
    for oid, obj in objects.items():
        if app and obj.get("al_app") != app:
            continue
        rtns = sorted(routines_by_obj.get(oid, []), key=lambda r: r["label"])
        outs = out_by_obj.get(oid, [])
        ins = in_by_obj.get(oid, [])

        packs[oid] = {
            "id": oid,
            "object": obj.get("label"),
            "object_type": obj.get("al_object_kind"),
            "app": obj.get("al_app"),
            "source_file": obj.get("source_file", ""),
            "routines": [
                {"name": r["label"], "kind": r.get("al_routine_kind")} for r in rtns
            ],
            # what THIS object does to others
            "calls": sorted({(e["relation"], label(e["target"]), app_of(e["target"]))
                             for e in outs if e["confidence"] == "EXTRACTED"}),
            # who reaches into THIS object
            "called_by": sorted({(e["relation"], label(e["source"]), app_of(e["source"]))
                                 for e in ins if e["confidence"] == "EXTRACTED"}),
            # event wiring (raises_event either direction)
            "publishes_events": sorted({label(e["target"]) for e in outs
                                        if e["relation"] == "raises_event"}),
            "reacts_to_events": sorted({(label(e["source"]), app_of(e["source"]))
                                        for e in ins if e["relation"] == "raises_event"}),
            # distinct neighbouring OBJECTS (for object→object vault wikilinks)
            "related_objects": sorted(
                {ol for e in outs if (ol := obj_label(e["target"])) and ol != obj.get("label")}
                | {ol for e in ins if (ol := obj_label(e["source"])) and ol != obj.get("label")}
            ),
            "counts": {"routines": len(rtns), "out": len(outs), "in": len(ins)},
        }
    return packs


def pack_hash(pack: dict) -> str:
    return hashlib.sha256(
        json.dumps(pack, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    export_path, outdir = sys.argv[1], sys.argv[2]
    app = None
    if "--app" in sys.argv:
        app = sys.argv[sys.argv.index("--app") + 1]

    doc = json.load(open(export_path, encoding="utf-8"))
    packs = build_packs(doc, app=app)
    manifest = {oid: pack_hash(p) for oid, p in packs.items()}

    import os
    os.makedirs(outdir, exist_ok=True)
    json.dump(packs, open(os.path.join(outdir, "packs.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    json.dump(manifest, open(os.path.join(outdir, "manifest.json"), "w", encoding="utf-8"),
              indent=2)
    scope = f"app={app}" if app else "whole-program"
    print(f"context packs ({scope}): {len(packs)} objects -> {outdir}/packs.json")
    # a quick sanity sample
    for oid in list(packs)[:3]:
        p = packs[oid]
        print(f"  {p['object']}  [{p['counts']['routines']} rtns, "
              f"{p['counts']['out']} out, {p['counts']['in']} in]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
