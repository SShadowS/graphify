#!/usr/bin/env python3
"""BC-Brain step 4 — local embeddings (offline).

Embed each object's text (LLM description if present, plus a compact structural
summary from its context pack) into a local vector index for semantic search —
"find the code that does X". Uses sentence-transformers locally (default
all-MiniLM-L6-v2, 384-dim); no embedding API, no data leaves the machine. For
~12k objects a brute-force cosine search (step 5) is instant, so no faiss/hnswlib
is needed.

Incremental: re-embeds only objects whose pack hash changed since the last run.

Output: index.npz  (vectors, ids, labels, apps) + index_manifest.json

Usage:
  python embed.py <outdir> [--model sentence-transformers/all-MiniLM-L6-v2]
  #   outdir must contain packs.json + manifest.json (step 1);
  #   uses descriptions.json (step 3) if present.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np


def embed_text(pack: dict, description: str | None) -> str:
    parts = [pack["object"], pack.get("object_type", ""), pack.get("app", "")]
    if description:
        parts.append(description)
    parts.append(" ".join(r["name"] for r in pack.get("routines", [])[:30]))
    if pack.get("calls"):
        parts.append("calls " + " ".join(r[1] for r in pack["calls"][:20]))
    if pack.get("reacts_to_events"):
        parts.append("reacts to " + " ".join(e[0] for e in pack["reacts_to_events"][:15]))
    return "  ".join(p for p in parts if p)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    outdir = sys.argv[1]
    model_name = (sys.argv[sys.argv.index("--model") + 1]
                  if "--model" in sys.argv else "sentence-transformers/all-MiniLM-L6-v2")

    packs = json.load(open(os.path.join(outdir, "packs.json"), encoding="utf-8"))
    manifest = json.load(open(os.path.join(outdir, "manifest.json"), encoding="utf-8"))
    desc_path = os.path.join(outdir, "descriptions.json")
    descriptions = json.load(open(desc_path, encoding="utf-8")) if os.path.exists(desc_path) else {}

    idx_path = os.path.join(outdir, "index.npz")
    man_path = os.path.join(outdir, "index_manifest.json")
    prev_manifest = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {}

    prior: dict[str, np.ndarray] = {}
    if os.path.exists(idx_path):
        z = np.load(idx_path, allow_pickle=True)
        for i, oid in enumerate(z["ids"]):
            prior[str(oid)] = z["vectors"][i]

    todo = [oid for oid in packs if manifest.get(oid) != prev_manifest.get(oid) or oid not in prior]
    print(f"objects: {len(packs)} | to (re)embed: {len(todo)} | model: {model_name}")

    if todo:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(model_name)
        texts = [embed_text(packs[oid], descriptions.get(oid)) for oid in todo]
        vecs = model.encode(texts, batch_size=64, normalize_embeddings=True,
                            show_progress_bar=len(todo) > 200)
        for oid, v in zip(todo, vecs):
            prior[oid] = np.asarray(v, dtype=np.float32)
            prev_manifest[oid] = manifest[oid]

    ids = list(packs.keys())
    vectors = np.vstack([prior[oid] for oid in ids]).astype(np.float32)
    labels = np.array([packs[oid]["object"] for oid in ids])
    apps = np.array([packs[oid].get("app", "") for oid in ids])
    np.savez(idx_path, vectors=vectors, ids=np.array(ids), labels=labels, apps=apps)
    json.dump(prev_manifest, open(man_path, "w", encoding="utf-8"), indent=2)
    print(f"index: {len(ids)} vectors ({vectors.shape[1]}-dim) -> {idx_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
