# AL Call-Graph → graphify Adapter

**Status:** spec (pre-implementation)
**Owners:** al-call-hierarchy engine (source side) + graphify (sink side)
**Goal:** feed graphify's knowledge-graph / vault / clustering / query stack with **engine-resolved** AL call edges instead of graphify's generic AST resolver, which cannot resolve AL dispatch.

---

## 1. Why this adapter exists

graphify turns a corpus into a NetworkX knowledge graph (`graph.json`), Leiden communities,
an Obsidian vault, HTML viz, GraphML, Neo4j Cypher, and an MCP/HTTP query surface. Its
Pass-1 code extractor is tree-sitter AST across ~25–36 languages. Two hard limits for the
"BC Brain" use case:

1. **AL is not one of graphify's tree-sitter languages.** No AL parser ⇒ no AL code graph.
2. Even if the grammar were bolted in, graphify resolves call edges by **generic
   name-matching**. AL call resolution needs: variable-type resolution, overload
   selection, implicit `Rec` / `SourceTable` dispatch, cross-app / external `.app` object
   targets, and event publisher→subscriber wiring. graphify's resolver produces
   `AMBIGUOUS` exactly where BC Brain most needs truth (process flow, integration points).

The al-call-hierarchy engine already does precise **whole-program** AL resolution — the
moat. This adapter is the seam: the engine owns **nodes + resolved edges**, graphify owns
**clustering + presentation + query**. Neither reimplements the other.

```
AL source ── tree-sitter-al ──► ENGINE (resolution, obligation taxonomy)
                                     │  emits graphify node-link fragments
                                     ▼
                              graphify build_from_json()
                                     │
                              cluster (Leiden) ──► graph.json · GRAPH_REPORT.md · Obsidian
                                                    vault · HTML · GraphML · Neo4j · MCP query
```

The grammar is ~5% of the problem; resolution is the other 95%. Plugging the grammar into
graphify hands graphify the 5% and leaves its weak resolver on the 95%. This adapter hands
graphify the finished 100%.

---

## 2. The two sides (ground truth)

### 2.1 Engine edge model — `src/program/resolve/edge.rs`

```
Edge { from: NodeId, site: SiteId, kind: EdgeKind, shape: DispatchShape,
       completeness: SetCompleteness, routes: Vec<Route> }

NodeId = RoutineNodeId { object: ObjectNodeId { app: AppRef, kind: ObjectKind, key: ObjKey },
                         name_lc, enclosing_member_lc, params_count, sig_fp }

Route { target: RouteTarget, evidence: Evidence, conditions: Vec<Condition>, witness: Witness }

EdgeKind      = Call | Run | ImplicitTrigger | EventFlow
DispatchShape = Exact | Polymorphic | Multicast | DynamicOpen
RouteTarget   = Routine(NodeId) | Builtin(BuiltinId) | AbiSymbol{key} | Unresolved
Evidence      = Source | Abi | Catalog | Opaque | Unknown
Condition     = RunTriggerGuarded | ManualBinding | SkipOnMissingLicense | SkipOnMissingPermission
Witness       = SourceSpan{file, span} | AbiSymbol{key} | CatalogEntry{id, catalog_version} | None
```

`classify_obligation(&Edge) -> ObligationOutcome`:
`Resolved | ConditionalResolved | HonestDynamic | HonestEmpty | Unknown`.
This is the honest taxonomy. **`Unknown` is the only true failure** — everything else is a
resolved target, a provably-dynamic dispatch, or a legal empty fan-out. The adapter must
preserve this distinction; it is the whole reason to use this engine.

Existing dump surface (`src/bin/aldump.rs`): `--l3-call-graph` (full call graph JSON),
`--l3-call-graph-stats`, `--program-call-graph-stats`, `--l3-event-graph`,
`--l3-cross-app`, `--l3-unknown-breakdown`. The adapter adds one more (see §5).

### 2.2 graphify graph model — `graphify/export.py`, `docs/how-it-works.md`

NetworkX node-link (`json_graph.node_link_data(G, edges="links")`). Ingest via
`graphify/build.py::build_from_json(extraction, directed=False)` /
`build(list[extraction])` / `build_merge(new_chunks, ...)`. Each extraction is a dict:

```jsonc
{
  "nodes": [
    { "id": "…", "label": "…", "file_type": "code",     // code|document|paper|image|rationale
      "source_file": "…", "source_location": "line:col" /* optional; obsidian frontmatter */ }
  ],
  "edges": [                                              // build.py accepts "edges" or "links"
    { "source": "…", "target": "…", "relation": "calls",
      "confidence": "EXTRACTED",                          // EXTRACTED|INFERRED|AMBIGUOUS
      "confidence_score": 1.0,                            // float; INFERRED uses a rubric
      "source_file": "…", "line": 123 /* optional */ }
  ],
  "hyperedges": []                                        // optional; group relationships
}
```

Confirmed downstream consumers of these attrs: `to_json`, `to_obsidian` (reads
`source_location`, `relation`, `confidence`, `file_type`), `to_cypher` / `push_to_neo4j`
(copy all scalar node/edge props), `to_graphml`, `to_html`, `to_svg`, `to_canvas`.
**Extra attributes survive**: node-link passes unknown keys through to `graph.json`, and the
Neo4j/GraphML exporters copy every scalar prop. So engine-specific fields (`al_object_kind`,
`obligation`, `evidence`, `dispatch_shape`) ride along losslessly and downstream ignores
what it doesn't recognise.

`prune_dangling_edges` drops any edge whose `source`/`target` node is absent ⇒ **every edge
must reference a node the adapter also emits** (matters for synthetic unresolved/dynamic
targets, §4.3).

---

## 3. Node mapping

One graphify node per AL **object**, one per **routine**, plus synthetic nodes for
builtin/external/unresolved/dynamic targets so no edge dangles.

| Engine entity | graphify `id` | `label` | `file_type` | extra attrs |
|---|---|---|---|---|
| Object (codeunit/table/page/report/…) | `al:obj:{app}/{kind}/{key}` | `Codeunit 80 "Sales-Post"` | `code` | `al_object_kind=codeunit`, `al_app`, `al_object_no` |
| Routine (procedure/trigger) | `al:rtn:{app}/{kind}/{key}#{name_lc}/{params_count}/{sig_fp}` | `Sales-Post.PostDocument()` | `code` | `al_object_kind`, `al_app`, `al_routine_kind` (procedure/trigger/event_pub/event_sub) |
| Builtin target (`RouteTarget::Builtin`) | `al:builtin:{BuiltinId}` | `Rec.Insert()` | `code` | `al_kind=builtin`, `catalog_id` |
| External / ABI target (`RouteTarget::AbiSymbol`) | `al:abi:{app}/{object_type}/{object_number}#{routine_name_lc}/{params_count}` | `«ext» "Some App"::Codeunit 5005.Post()` | `code` | `al_kind=external`, `abi_event_kind` |
| Synthetic unresolved (§4.3) | `al:unresolved:{caller_id}#{callee_fp}` | `«unresolved» PostSomething()` | `code` | `al_kind=unresolved` |
| Synthetic dynamic (§4.3) | `al:dynamic:{caller_id}#{site_span}` | `«dynamic» dispatch` | `code` | `al_kind=dynamic`, `open_world_reason` |

Object→routine containment edge: `relation="contains"` (matches graphify's own
file→function convention), `confidence="EXTRACTED"`.

`source_file` / `source_location`:
- Routine node: from the definition span (engine's `Witness::SourceSpan{file, span}` on the
  routine, or the routine's own def anchor). `source_location = "{start_line}:{start_col}"`.
- Object node: the object's declaration file.
- Synthetic/builtin/external nodes: `source_file` omitted or set to the dependency `.app`
  identity; no `source_location`.

### 3.1 Stable-id caveat — resolve `AppRef`

`AppRef(u32)` is an **interned index**, assignment-order dependent within a run — NOT stable
across runs or workspaces. The `{app}` component of every id above MUST be the resolved app
**identity** (publisher+name+version, or the app GUID), never the raw `AppRef` integer.
graphify merges and wikilinks by id; unstable ids break incremental `build_merge` and
Obsidian links. The exporter resolves `AppRef → AppIdentity` once and uses a slug
(e.g. `microsoft.base-application`) in ids.

---

## 4. Edge mapping — the value

**Fan-out fidelity:** one graphify edge **per route**. A `Polymorphic`/`Multicast` edge with
N routes becomes N graphify edges sharing `source`, each to its own `target`. Do not collapse
fan-out — the multiple targets are the integration wiring BC Brain wants.

### 4.1 Relation by `EdgeKind` × target

| Engine | graphify `relation` |
|---|---|
| `EdgeKind::Call` → `Routine` | `calls` |
| `EdgeKind::Call` → `Builtin` | `calls_builtin` |
| `EdgeKind::Call` → `AbiSymbol` | `calls_external` |
| `EdgeKind::Run` | `runs` (Codeunit.Run / Report.Run / Page.RunModal) |
| `EdgeKind::ImplicitTrigger` | `triggers` (table/page trigger fired by a DB op) |
| `EdgeKind::EventFlow` (publisher → subscriber) | `raises_event` |

Direction: always caller/publisher = `source`, callee/subscriber = `target`. Emit the true
direction explicitly; graphify's undirected storage canonicalises endpoint order but
preserves direction via `_src`/`_tgt` — set those, or pass `directed=True` to `build`.

`EventFlow` edges are the crown jewel: they encode data-is-control-flow integration wiring
(publisher object → every subscriber routine) that no AST resolver recovers. Tag them so the
vault/report can surface "integration points" as a first-class view.

### 4.2 Confidence bridge — honest, no laundering

Engine per-route `Evidence` + edge `ObligationOutcome` → graphify's 3-tier
`confidence` / `confidence_score`. Full engine taxonomy is **also** preserved in edge attrs
`obligation`, `evidence`, `dispatch_shape`, `conditions` so nothing is lost.

| Engine route/obligation | graphify `confidence` | `confidence_score` | edge attrs |
|---|---|---|---|
| `Evidence::Source` (in-source resolved) | `EXTRACTED` | 1.0 | `evidence=source` |
| `Evidence::Catalog` (platform builtin) | `EXTRACTED` | 1.0 | `evidence=catalog` — builtin is NOT a hole |
| `Evidence::Abi` / `Opaque` (dep boundary) | `EXTRACTED` | 1.0 | `evidence=abi`, `boundary=true` — resolved to a real external symbol, body unavailable |
| `ConditionalResolved` (all routes `ManualBinding`) | `EXTRACTED` | 1.0 | `condition=manual_binding` — real target, fires only on explicit `BindSubscription` |
| `HonestDynamic` (`DispatchShape::DynamicOpen`) | `INFERRED` | 0.5 | `obligation=honest_dynamic`, `open_world_reason=…` — provably runtime-typed, not a failure |
| `HonestEmpty` (legal empty fan-out) | `INFERRED` | 0.5 | `obligation=honest_empty` — emit edge to synthetic dynamic node so it is visible |
| `ObligationOutcome::Unknown` (**true failure**) | `AMBIGUOUS` | 0.2 | `obligation=unknown` — surfaces in `GRAPH_REPORT.md` for review |

Rationale: graphify has only three confidence tiers, so `HonestDynamic`/`HonestEmpty` map to
`INFERRED` (not `AMBIGUOUS`) to avoid mislabelling provable dynamics as "wrong", while
`Unknown` — the metric the engine drives toward zero — maps to `AMBIGUOUS` so graphify's
existing review report becomes a live worklist for eliminating real holes. The precise
engine classification always survives in `obligation`/`evidence` for anyone who wants it.

### 4.3 Synthetic targets (avoid dangling-edge pruning)

`prune_dangling_edges` deletes edges to missing nodes. So:
- `RouteTarget::Unresolved` (`Unknown` obligation): emit a synthetic
  `al:unresolved:{caller}#{callee_fp}` node and point the `AMBIGUOUS` edge at it. Label with
  the unresolved callee text so the review report is actionable.
- `HonestDynamic` / `HonestEmpty` with zero concrete routes: emit a synthetic
  `al:dynamic:{caller}#{site}` node carrying `open_world_reason`, point the `INFERRED` edge
  at it. Keeps "this call is genuinely dynamic" visible rather than silently dropped.

Synthetic nodes are deterministic (id derived from caller + site) so `build_merge` dedups
them across incremental runs.

### 4.4 Optional hyperedges

`hyperedges` (group relationships over 3+ nodes) are a natural fit for AL groupings that are
not pairwise: an **event and all its subscribers**, or an **interface and all its
implementers**. Phase 2 — emit one hyperedge per publisher event `{id, label, nodes:[pub,
sub1, sub2, …]}`. Optional; the pairwise `raises_event` edges already carry the wiring.

---

## 5. Components to build

### 5.1 Engine exporter — `aldump --graphify-export <workspace>`

New subcommand in `src/bin/aldump.rs` (sibling of `--l3-call-graph`). Walks the **already
computed** `Vec<Edge>` (same in-memory graph the stats commands use — no re-resolution) plus
the object/routine tables, and prints a single graphify extraction document
`{ "nodes": [...], "edges": [...], "hyperedges": [] }` to stdout.

- Reuses resolution output verbatim — the exporter is a pure projection, so it cannot drift
  from the stats the engine reports.
- Resolves `AppRef → AppIdentity` for stable ids (§3.1).
- New module `src/program/graphify_export.rs` holds the mapping (§3, §4) and a golden test
  against a small fixture workspace so the schema contract is pinned.
- Deterministic ordering (sort nodes/edges by id) for reproducible diffs and clean
  `build_merge`.

Why a native Rust exporter rather than transforming `--l3-call-graph` JSON in Python: the
`--l3-call-graph` projection is shaped for the differential/goldens, not for graphify;
projecting the `Edge` model directly is lossless and avoids a second brittle schema.

### 5.2 graphify ingest — `graphify import-graph <file.json>`

Thin entry in `graphify/__main__.py` that reads the extraction document and calls the
**existing** pipeline — no new graph logic:

```python
G = build_from_json(doc, directed=True)          # graphify/build.py
communities, labels, cohesion = cluster(G)       # graphify/cluster.py (Leiden)
to_json(G, communities, "graphify-out/graph.json")
to_obsidian(G, communities, "graphify-out/vault", labels, cohesion)
# to_html / to_graphml / to_cypher / push_to_neo4j / report as desired
```

Incremental: on re-export, use `build_merge(new_chunks=[doc], existing=graph.json)` so
unchanged objects are preserved and only changed files' fragments update (pairs with the
engine's own incremental indexing). Emitting **per-object fragments** (one extraction dict
per AL object) instead of one monolith makes `build_merge`'s SHA-cache and auto-merge do
file-level incremental updates for free.

---

## 6. What each side keeps owning

| Concern | Owner |
|---|---|
| AL parse, whole-program resolution, obligation taxonomy | engine |
| Node/edge id scheme, confidence bridge, `AppRef` stabilisation | engine exporter (§5.1) |
| Leiden clustering, community labels, cohesion | graphify (unchanged) |
| Obsidian vault, HTML, GraphML, Neo4j, SVG, Canvas | graphify (unchanged) |
| MCP / HTTP query surface, token-compact re-query | graphify (unchanged) |
| Semantic NL descriptions per object (LLM pass) | graphify Pass-3 / downstream, seeded by engine graph |

The LLM description layer ("what does Codeunit 80 do") is graphify's existing doc/rationale
pass, now **grounded** by the engine's resolved edges instead of guessed ones — the
descriptions can cite real callers/callees/subscribers.

---

## 7. Edge cases & decisions

- **Builtin edges**: kept (as `EXTRACTED` `calls_builtin`) so the graph is complete and
  honest; downstream can filter by `evidence=catalog` if a builtin-free view is wanted.
  They are not holes and must not be dropped or counted against resolution.
- **Overloads**: distinct routines (id includes `params_count`+`sig_fp`) ⇒ distinct nodes.
  Never merge overloads; the whole point is that the engine picks the right one.
- **External bodies unavailable** (`Opaque`): still `EXTRACTED` with `boundary=true` — the
  edge is resolved to a real symbol; only the body is out of scope.
- **Direction on undirected storage**: set `_src`/`_tgt` or build `directed=True`; otherwise
  `calls`/`raises_event` arrows flip in HTML/Obsidian.
- **>5000 nodes**: graphify's HTML viz cap. A full BC workspace vastly exceeds this — expect
  to use `--no-viz` + GraphML/Neo4j/vault for large graphs, or emit per-app subgraphs. The
  `graph.json` / vault / query paths have no such cap.
- **Determinism**: no `Date.now()`/random in the exporter; stable id + sorted output so
  goldens and `build_merge` are reproducible.

---

## 8. Phased plan

1. **P0 — vertical slice.** `--graphify-export` over one small fixture app: objects,
   routines, `contains`, `calls` (Source only). graphify `import-graph` → `graph.json` +
   vault. Prove the seam end-to-end.
2. **P1 — full taxonomy.** All `EdgeKind`s, the confidence bridge (§4.2), synthetic
   unresolved/dynamic nodes, `AppRef` stabilisation, golden test on the fixture.
3. **P2 — integration views.** `EventFlow` `raises_event` edges + event/subscriber
   hyperedges; a "integration points" report/vault section. Cross-app dep objects as
   external nodes.
4. **P3 — incremental.** Per-object fragments + `build_merge`; wire to the engine's file
   watcher so vault/graph update on edit.
5. **P4 — grounded descriptions.** graphify LLM pass seeded by engine edges for per-object
   NL summaries; vectorise the vault for semantic search (graphify already needs no separate
   embedding step for community shape, but semantic search over descriptions is additive).

---

## 9. Verification

- **Contract golden** (engine side): `--graphify-export` on the P0 fixture pinned to a
  golden extraction document; any schema/mapping change shows in the diff.
- **Round-trip test** (graphify side): `import-graph` on that golden yields a `graph.json`
  whose node/edge counts and confidence histogram match the engine's
  `--program-call-graph-stats` for the same fixture (resolved↔EXTRACTED,
  unknown↔AMBIGUOUS). This is the anti-laundering check: the graphify confidence
  distribution must reproduce the engine's obligation histogram, not improve on it.
- **No dangling edges**: assert `prune_dangling_edges` removes zero edges (every target has a
  node).
