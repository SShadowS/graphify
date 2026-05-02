# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`graphify` is a Python library + CLI that turns a folder of mixed inputs (code, docs, PDFs, images, audio, video) into a queryable NetworkX knowledge graph. It is published on PyPI as `graphifyy` (double-y) and ships an AI-coding-assistant skill (`/graphify`) that wraps the same pipeline for Claude Code, Codex, OpenCode, Cursor, Gemini CLI, Aider, OpenClaw, Factory Droid, Trae, Hermes, Kiro, and Google Antigravity.

The repo doubles as the source of truth for that skill — the platform-specific skill markdown files (`graphify/skill*.md`) are package data, copied to per-platform locations by `graphify install`.

There is a graphify graph for this repo at `graphify-out/`. AGENTS.md instructs assistants to read `graphify-out/GRAPH_REPORT.md` before answering architecture questions and to run `graphify update .` after editing code so the AST graph stays current. Run that yourself when you finish modifying `.py` files.

## Common commands

Dev install (matches CI):
```bash
pip install -e ".[mcp,pdf,watch]"
pip install pytest
```

Optional extras live in `pyproject.toml` under `[project.optional-dependencies]`: `mcp`, `neo4j`, `pdf`, `watch`, `svg`, `leiden`, `office`, `video`, `kimi`, `sql`, `all`. `leiden` (graspologic) is gated to `python_version < '3.13'`.

Test:
```bash
pytest tests/ -q --tb=short                       # full suite
pytest tests/test_extract.py -q                   # one file
pytest tests/test_extract.py::test_python_calls -q  # one test
pytest tests/ -k "rationale" -q                   # by name
```

All tests are pure unit tests — no network, no filesystem writes outside `tmp_path`. Don't introduce tests that violate this.

End-to-end smoke (CI step):
```bash
graphify --help
graphify install        # writes ~/.claude/skills/graphify/SKILL.md and CLAUDE.md entry
```

CI runs on Ubuntu, Python 3.10 and 3.12 (`.github/workflows/ci.yml`). Branches that trigger CI: `v1`–`v4`, `main`. Current dev branch is `v6` — when adding CI matrix changes, also update the trigger list.

## Architecture (big picture)

Pipeline is a flat sequence of pure functions, each in its own module under `graphify/`. They communicate via plain dicts and `nx.Graph`; no shared state outside `graphify-out/`:

```
detect() → extract() → build_graph() → cluster() → analyze() → report() → export()
```

| Module | Role |
|---|---|
| `detect.py` | File discovery, type classification (`FileType`: code/document/paper/image/video), `.graphifyignore` honoring, sensitive-file skipping, corpus health thresholds |
| `extract.py` | Deterministic tree-sitter AST extraction for 25+ languages. One `extract_<lang>` per language, dispatched by suffix. Cross-file import resolution (`_resolve_cross_file_imports`, `_resolve_cross_file_java_imports`). SQL has its own AST path. AL (Microsoft Dynamics 365 Business Central) has a dedicated path that goes far beyond AST: property-driven object refs (`SourceTable`, `RunObject`, `Implements`, `IncludedPermissionSets`), field `TableRelation` foreign keys, FlowField `CalcFormula` (Lookup/Sum/Count/Average/Min/Max/Exist), report/query/xmlport dataitems, permission set grants, test framework (`Subtype=Test`, `[Test]`, `[HandlerFunctions]`), trigger taxonomy (OnRun/OnInsert/...), obsolete metadata, XML-doc + inline rationale, enum value child nodes, procedure overload disambiguation by signature, numeric `Codeunit.Run(N)` resolved against an `(kind, object_id) → nid` map across files, event subscribers/publishers sharing canonical event nodes (with ObjectType + element_name to avoid collisions), and `#if/#elif/#else` preprocessor branches captured as `version_gated` attributes. AL `app.json` manifests are ingested separately via `extract_al_app_json` for cross-app dependency graphs. `LanguageConfig` dataclass parameterizes the generic extractor for the simpler languages. |
| `llm.py` | Direct LLM backend for semantic extraction (Claude or Kimi K2.6) — used outside Claude Code. The default pipeline uses Claude Code subagents driven by `skill.md`, not this module. |
| `transcribe.py` | Local faster-whisper transcription for video/audio. Domain-aware prompt derived from corpus god nodes. Cached to `graphify-out/transcripts/`. |
| `build.py` | Merges extraction dicts into one `nx.Graph`. Validates against the schema in `validate.py` first. |
| `cluster.py` | Leiden community detection (graspologic) + cohesion scoring. Topology-only — no embeddings. |
| `analyze.py` | God nodes (highest degree), surprising connections (composite-scored), suggested questions. |
| `report.py` | Renders `GRAPH_REPORT.md`. |
| `export.py` / `wiki.py` | `graph.json`, `graph.html` (vis.js), `graph.svg`, `graph.graphml`, Obsidian vault, Wiki markdown. |
| `serve.py` | MCP stdio server exposing `query_graph`, `get_node`, `get_neighbors`, `shortest_path`. |
| `cache.py` | SHA256 content-addressed cache. Re-runs only re-extract changed files. |
| `manifest.py` | Per-file mtime/size manifest. Always gitignore — invalid after `git clone`. |
| `ingest.py` | URL → file (papers, tweets, videos via yt-dlp). |
| `watch.py` / `hooks.py` | `--watch` background sync; git post-commit/post-checkout hooks installed by `graphify hook install`. |
| `security.py` | All external input passes through here: `validate_url` (http/https only, no `file://` redirects), `safe_fetch` (size + timeout caps), `validate_graph_path` (must resolve inside `graphify-out/`), `sanitize_label` (control-char strip, 256-char cap, HTML-escape). |
| `validate.py` | Enforces extraction-output schema before `build_graph` consumes it. |
| `__main__.py` | CLI dispatch and per-platform installers. `_PLATFORM_CONFIG` is the platform-install registry. |

### Extraction output schema

Every extractor returns:
```json
{
  "nodes": [{"id": "stem_entity", "label": "...", "file_type": "code|document|paper|image|concept", "source_file": "...", "source_location": "L42"}],
  "edges": [{"source": "...", "target": "...", "relation": "calls|imports|...", "confidence": "EXTRACTED|INFERRED|AMBIGUOUS", "confidence_score": 1.0}],
  "hyperedges": []
}
```

Node IDs must be `lowercase`, `[a-z0-9_]` only — `_make_id()` enforces this. To avoid collisions when files share a stem across directories, `_file_stem()` qualifies with the parent dir name (see #550).

### Confidence labels

- `EXTRACTED` — explicit in source (import statement, direct call). Always score `1.0`.
- `INFERRED` — reasonable deduction (call-graph second pass, semantic similarity). Has a `confidence_score`.
- `AMBIGUOUS` — uncertain, flagged for human review.

Preserve these labels end-to-end. Don't silently downgrade INFERRED to EXTRACTED.

### Adding a new language

1. Add `extract_<lang>(path: Path) -> dict` in `extract.py`. Prefer the generic `_extract_generic(path, LanguageConfig(...))` path over rewriting the AST walk.
2. Register the suffix in the `extract()` dispatch in `extract.py` and in `collect_files()` in `detect.py` (`CODE_EXTENSIONS`) and `_WATCHED_EXTENSIONS` in `watch.py`.
3. Add the tree-sitter package to `pyproject.toml` `dependencies`.
4. Add a fixture under `tests/fixtures/sample.<ext>` and tests in `tests/test_languages.py` (and `tests/test_multilang.py` if it has cross-file imports).

### Cross-platform skill installs

`graphify install` (and `graphify <platform> install`) writes per-platform skill files and, where supported, hooks that surface the graph before file searches. The hook payload tells the assistant: "graph exists, read `GRAPH_REPORT.md` first." Hook syntax differs per platform (Bash matcher for Claude/Codex, `BeforeTool` for Gemini, `tool.execute.before` JS plugin for OpenCode, `alwaysApply: true` rule files for Cursor/Antigravity/Kiro). When changing install behavior, exercise all platforms in `_PLATFORM_CONFIG` — the skill files diverge per platform on purpose (e.g. `skill-windows.md` is PowerShell-friendly, `skill-vscode.md` is Python-only).

## Conventions

- All modules import lazily at the package top level (`graphify/__init__.py`) so `graphify install` works before optional extras are present. Don't put eager imports of optional deps in `__init__.py`.
- Optional dependencies are imported inside the function that needs them, with a clear "install graphifyy[<extra>]" error message on `ImportError`.
- Outputs always land in `graphify-out/`. Don't write elsewhere from pipeline functions.
- Code files never leave the machine for extraction (tree-sitter is local). Audio never leaves the machine (faster-whisper is local). Only docs/papers/images go to the model API. Preserve this boundary.
- The `--directed` flag changes the graph type — code paths must handle both `nx.Graph` and `nx.DiGraph`.
- Issue-numbered fix commits are the norm (`fix #623 #621 ...`). When fixing reported bugs, reference the issue number in the commit subject.
