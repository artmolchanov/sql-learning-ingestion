# sql-learning-ingestion-v0

Prototype repository for an **AI-native learning-ingestion / learning-representation subsystem**.

This repo turns raw SQL teaching materials into **structured, inspectable learning ingredients** for one bounded domain:

> Write basic SQL queries for simple analytical tasks on a single table.

It does **not** build the downstream adaptive tutor/runtime. It builds the upstream representation that a future runtime could consume.

## What the system produces

- `graph.json` — skill graph, prerequisites, objectives, misconceptions, mastery evidence, confidence markers
- `assets.json` — aligned learning assets
- `profiles.json` — learner goal profiles
- `critique_final.json` — critique issues and status
- `clarification_questions.json` — oracle question pack
- `trace.json` — run trace with stage logs and metrics
- `export_summary.json` — export summary and release-oriented metrics
- `eval_report.json` — primary no-gold evaluation with optional reference-mode gold comparison

## What is in scope

Bounded single-table SQL basics only:

- table / row / column mental model
- `SELECT`
- `FROM`
- `WHERE`
- `ORDER BY`
- `LIMIT`
- `COUNT`, `SUM`, `AVG`
- `GROUP BY` basics
- composition of simple query patterns

## What is out of scope

- joins
- subqueries
- window functions
- DDL / DML
- SQL optimization
- full adaptive runtime behavior
- long-term learner memory
- online experimentation
- multilingual authoring
- rich authoring UI

## Design principles

1. **Inspectable over magical**  
   Every stage writes artifacts that can be reviewed and diffed.

2. **Deterministic checks first**  
   Structural truth is enforced by code, not by model judgment.

3. **Model-based where semantics matter**  
   Extraction, critique synthesis, and question wording use GPT-5.4 through a thin adapter.

4. **Single bounded domain**  
   This repo intentionally stays narrow so behavior is testable.

5. **One clarification round max**  
   v0 must improve after one oracle loop, not depend on endless review.

6. **Stable IDs and provenance**  
   Objects should be traceable back to source chunks and stable across deterministic reruns.

## End-to-end workflow

1. Load source pack from `data/raw/`
2. Normalize source files into chunked text with provenance
3. Extract candidate pedagogical objects
4. Build a draft graph and initial asset links
5. Run deterministic integrity + coverage checks
6. Synthesize critique issues
7. Apply safe auto-repairs only
8. Generate targeted clarification questions
9. Apply oracle answers from YAML
10. Export final bundle
11. Evaluate as a no-gold working system, with optional comparison against `data/gold/`

## Deterministic vs model-based split

### Deterministic

- schema validation
- enum validation
- ID normalization and uniqueness
- reference integrity
- prerequisite cycle detection
- objective / evidence / asset coverage counting
- out-of-scope detection by configured allow-list
- export completeness
- issue closure bookkeeping
- bundle writing
- no-gold release gates and IWS bookkeeping
- optional gold comparison metrics (exact + normalized matching)

### Model-based

- extraction of candidates from raw source text
- wording of objectives and remediation snippets
- critique synthesis from draft artifacts + deterministic findings
- compression of unresolved issues into 3–5 clarification questions
- optional patch suggestion drafting (deterministic patcher remains source of truth)

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# validate schemas / models
pytest -q tests/test_models.py tests/test_graph_integrity.py

# run draft ingestion
python -m src.cli.run_ingestion   --source-pack data/raw   --out data/runs/run_0001

# run clarification loop
python -m src.cli.run_clarification   --run-dir data/runs/run_0001   --oracle-file data/raw/oracle_hidden.yaml

# validate the no-gold working bundle
python -m src.cli.validate_bundle   --run-dir data/runs/run_0001

# optional reference-mode comparison against gold
python -m src.cli.eval_run   --run-dir data/runs/run_0001   --gold-dir data/gold
```

## Expected run directory

```text
data/runs/run_0001/
  ingestion_run.json
  normalized_chunks.jsonl
  candidate_objects.json
  graph_draft.json
  assets_draft.json
  critique.json
  repair_log.json
  clarification_questions.json
  oracle_answers_applied.json
  graph_final.json
  assets_final.json
  profiles.json
  critique_final.json
  trace.json
  export_summary.json
  eval_report.json
```

## Current v0 boundaries

- PDF ingestion is text-only in v0
- one canonical SQL dialect
- one canonical sample table schema
- one hidden oracle answer file
- no SQL execution engine
- no automated grading against a live database
- no GUI; CLI + files only

## Deferred from v0

- multiple domains
- richer confidence calibration
- semantic matching powered by an LLM judge
- enterprise privacy / deployment variants
- richer asset generation beyond minimal coverage
- runtime delivery and learner adaptation
- curriculum generation beyond the bounded SQL slice

## Development order

1. schemas + models + deterministic validators
2. ingestion and normalized chunk writing
3. graph build on seeded candidate fixtures
4. critique + safe repair
5. clarification + update loop
6. export + evaluation against gold
7. prompt and heuristic refinement

Read these next:

- `PROJECT_BRIEF.md`
- `ARCHITECTURE.md`
- `OBJECT_MODEL.md`
- `EVAL_SPEC.md`
- `BUILD_PLAN.md`
- `TASK.md`
