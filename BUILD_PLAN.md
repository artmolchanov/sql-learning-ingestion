# BUILD_PLAN

## Build strategy

Implement the repo in small, testable phases. Each phase should leave the repository in a runnable, validated state.

## Phase 0 — Repo foundation

**Objective**
Create the repo skeleton, source-of-truth docs, schemas, and task framing.

**Files**
- `README.md`
- `PROJECT_BRIEF.md`
- `ARCHITECTURE.md`
- `OBJECT_MODEL.md`
- `EVAL_SPEC.md`
- `BUILD_PLAN.md`
- `AGENTS.md`
- `TASK.md`
- `docs/decisions.md`
- `docs/open-questions.md`
- `schemas/*.json`
- `data/gold/README.md`
- `data/raw/README.md`
- `prompts/README.md`
- `tests/README.md`

**Done when**
- repo structure exists
- docs are consistent
- schemas exist for all main artifacts
- no ambiguity about v0 scope

## Phase 1 — Models and deterministic validators

**Objective**
Lock the typed object model and implement structural validation.

**Files**
- `pyproject.toml`
- `src/models/enums.py`
- `src/models/common.py`
- `src/models/graph.py`
- `src/models/assets.py`
- `src/models/critique.py`
- `src/models/clarify.py`
- `src/models/trace.py`
- `src/models/export.py`
- `src/graph/integrity.py`
- `src/export/summary.py`
- `tests/test_models.py`
- `tests/test_graph_integrity.py`

**Done when**
- invalid objects fail fast
- IDs and refs validate
- prerequisite cycle detection works
- bundle completeness checks run in tests

## Phase 2 — Ingestion and normalized chunks

**Objective**
Turn raw source files into normalized chunk artifacts with provenance.

**Files**
- `src/config/settings.py`
- `src/config/loader.py`
- `src/ingest/loader.py`
- `src/ingest/normalize.py`
- `src/ingest/chunk.py`
- `src/ingest/manifest.py`
- `src/cli/run_ingestion.py`
- `tests/fixtures/*`
- `tests/test_ingest.py`

**Done when**
- source pack loads from manifest
- normalized chunks are written deterministically
- trace captures ingest warnings and metrics
- no model calls are required yet

## Phase 3 — Extraction and graph build

**Objective**
Produce a first draft graph and assets from normalized chunks.

**Files**
- `src/extract/prompt_loader.py`
- `src/extract/adapter.py`
- `src/extract/parser.py`
- `src/extract/extractor.py`
- `src/graph/ids.py`
- `src/graph/normalize.py`
- `src/graph/dedupe.py`
- `src/graph/build.py`
- `prompts/extract_candidates.md`
- `tests/test_graph_build.py`

**Done when**
- candidate extraction can be run through a stubbed adapter in tests
- graph draft is built from candidate fixtures
- stable IDs are assigned
- structural validators pass on the built graph

## Phase 4 — Critique and safe repair

**Objective**
Detect meaningful gaps and repair what is safe.

**Files**
- `src/critique/deterministic.py`
- `src/critique/llm_critic.py`
- `src/critique/issue_builder.py`
- `src/critique/repair.py`
- `prompts/critique_graph.md`
- `tests/test_critique.py`
- `tests/test_repair.py`

**Done when**
- known seeded ablations are surfaced as issues
- issue severities are assigned
- safe repairs are applied deterministically
- repair logs show before/after changes

## Phase 5 — Clarification and update

**Objective**
Complete one oracle loop and rebuild the graph.

**Files**
- `src/clarify/questions.py`
- `src/clarify/oracle.py`
- `src/update/patcher.py`
- `src/update/confidence.py`
- `src/update/issue_status.py`
- `src/cli/run_clarification.py`
- `prompts/generate_questions.md`
- `prompts/apply_oracle_patch.md`
- `tests/test_clarification.py`
- `tests/test_update.py`

**Done when**
- unresolved issues become <= 5 targeted questions
- oracle answers load from YAML
- patcher updates graph/assets deterministically
- issue closure rate improves after update

## Phase 6 — Export and evaluation

**Objective**
Write the final bundle and compare against gold.

**Files**
- `src/export/bundle.py`
- `src/eval/matching.py`
- `src/eval/metrics.py`
- `src/eval/compare.py`
- `src/eval/report.py`
- `src/cli/eval_run.py`
- `src/cli/validate_bundle.py`
- `tests/test_export.py`
- `tests/test_eval.py`

**Done when**
- export bundle is complete and schema-valid
- eval report is written
- before/after oracle comparison shows meaningful change
- README quickstart works end to end on fixtures

## Phase 7 — Hardening and demo polish

**Objective**
Make the repo interview/demo ready.

**Files**
- prompt revisions
- fixture improvements
- `docs/decisions.md`
- `docs/open-questions.md`
- `README.md`
- selected tests and snapshots

**Done when**
- happy path is stable
- known failures are documented
- repo tells a clear story in under 10 minutes
- the implementation order is obvious to a new engineer or Codex

## Non-negotiables across all phases

- no drift into downstream runtime tutoring
- no unsupported advanced SQL
- deterministic checks remain the source of truth for structure
- raw model output is never treated as validated typed data
- every new stage writes trace info
- every new module gets at least one direct test
