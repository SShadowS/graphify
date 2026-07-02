#!/usr/bin/env python3
"""BC-Brain step 5 — semantic search.

Embed a natural-language query with the same local model and return the nearest
AL objects by cosine similarity over the index (step 4). Brute-force over ~12k
384-dim vectors is sub-millisecond, so no vector DB is needed.

Usage:
  python query.py <outdir> "how does the app send documents by email" [-k 8] [--app <slug>]
"""
from __future__ import annotations

import os
import sys

import numpy as np


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    outdir, query = sys.argv[1], sys.argv[2]
    k = int(sys.argv[sys.argv.index("-k") + 1]) if "-k" in sys.argv else 8
    app = sys.argv[sys.argv.index("--app") + 1] if "--app" in sys.argv else None
    model_name = (sys.argv[sys.argv.index("--model") + 1]
                  if "--model" in sys.argv else "sentence-transformers/all-MiniLM-L6-v2")

    z = np.load(os.path.join(outdir, "index.npz"), allow_pickle=True)
    vectors, labels, apps = z["vectors"], z["labels"], z["apps"]

    from sentence_transformers import SentenceTransformer
    q = SentenceTransformer(model_name).encode([query], normalize_embeddings=True)[0]
    sims = vectors @ q  # cosine (vectors + query are L2-normalized)

    order = np.argsort(-sims)
    shown = 0
    print(f'query: "{query}"' + (f"  (app={app})" if app else ""))
    for i in order:
        if app and apps[i] != app:
            continue
        print(f"  {sims[i]:.3f}  {labels[i]}  [{apps[i]}]")
        shown += 1
        if shown >= k:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
