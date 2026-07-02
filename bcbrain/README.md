# BC-Brain — the consumption layer

Turns the AL engine's **precise whole-program call graph** into a browsable,
searchable, LLM-described knowledge base of a Business Central codebase. Every
connection is grounded in the engine's resolved edges — not guessed from names —
so descriptions and search are trustworthy.

```
aldump --graphify-export <ws>  ──►  export.json  (nodes + edges + hyperedges)
                                        │
   step 1  pack.py      ──►  packs.json + manifest.json   (grounded context per object)
   step 2  vault.py     ──►  vault/*.md                    (Obsidian notes, wikilinked)
   step 3  describe.py  ──►  descriptions.json             (grounded LLM summaries, Batch API)
   step 4  embed.py     ──►  index.npz                     (local embeddings, offline)
   step 5  query.py     ──►  semantic search               ("find the code that does X")
```

Steps 1, 2, 4, 5 run fully **offline**. Step 3 calls Claude (your key).
Every step is **incremental** — driven by the step-1 pack hash, so after an edit
only the objects whose graph neighbourhood actually changed are re-described /
re-embedded.

## Run it

```bash
# 0. Export the resolved graph from the engine (whole program, or a scope)
aldump --graphify-export <workspace> > export.json

# 1. Context packs — one grounded pack per object
python pack.py export.json out/                 # whole program
python pack.py export.json out/ --app continia-document-output   # or one app

# 2. Obsidian vault — open out/vault/ as a vault
python vault.py out/packs.json out/vault out/descriptions.json   # 3rd arg optional

# 3. Grounded LLM descriptions (needs ANTHROPIC_API_KEY or `ant auth login`)
python describe.py out/packs.json out/ --model claude-opus-4-8
#   re-run after step 2 to fold descriptions into the vault

# 4. Local embeddings (downloads a ~90MB model once, then offline)
python embed.py out/

# 5. Semantic search
python query.py out/ "how does the app send documents by email" -k 8
python query.py out/ "GDPR delete customer data" --app continia-document-output
```

## What grounds it

Each context pack (step 1) contains only engine-resolved facts about an object:
its identity, routines, what it **calls**, what **calls it**, and its **event
wiring** (publishes / reacts-to). The description prompt (step 3) forbids
inventing anything beyond those facts, so the LLM summarizes real behavior. The
event wiring is only complete because the engine resolves platform table/page
events and implicit-`Sender` subscribers (see the engine's resolve fixes) — so
"reacts to `Customer.OnAfterDeleteEvent`" is a fact, not a guess.

## Cost (whole program ≈ 11.7k objects, Batch API, one-time)

Batch API is 50% off standard pricing; each object is ~one short request
(~400 input + ~150 output tokens).

| Model (`--model`) | Batch price (in/out per MTok) | ≈ full run |
|---|---|---|
| `claude-opus-4-8` (default) | $2.50 / $12.50 | **~$35** |
| `claude-haiku-4-5` | $0.50 / $2.50 | **~$7** |

Incremental re-runs cost only for changed objects. Scope with `--app` to describe
just your product family first.

## Validation (this repo)

Built + run on the real `DocumentOutput/Cloud` workspace (Continia + MS deps):
- **553 CDO objects** → grounded packs → 553 vault notes → 553×384-dim local index.
- Semantic search (no descriptions yet) already precise: "send documents by email"
  → *CDO Send Mail Management*; "GDPR delete customer data" → *CDO Data Delete
  Handler*; "print report to PDF" → *CDO Printer List / Report Layout Management*.
- Step 3 (LLM descriptions) is coded against the Claude Batch API and gated by the
  pack manifest; run it with your key to enrich the notes and embeddings.

## Requirements

`pip install anthropic sentence-transformers numpy` (steps 4–5 also implicitly use
scikit-learn/torch via sentence-transformers). No faiss/hnswlib — brute-force
cosine over ~12k vectors is sub-millisecond.
