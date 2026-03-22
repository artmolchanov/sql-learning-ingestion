# ARCHITECTURE

## System boundary

This repository owns the **upstream pedagogical structuring pipeline** only.

It starts from a raw source pack and ends with a versioned export bundle plus an evaluation report.

It does **not** implement the downstream learner-facing runtime. The only runtime-facing responsibility here is to produce clean interfaces and artifacts that a future runtime could consume.

## Top-level flow

```text
raw sources
  -> ingest.normalize
  -> extract.candidates (LLM)
  -> graph.build
  -> critique.deterministic
  -> critique.llm_synthesis
  -> critique.repair_safe
  -> clarify.generate_questions
  -> update.apply_oracle_answers
  -> export.bundle
  -> eval.no_gold_primary
  -> eval.compare_to_gold (optional reference mode)
```

## Pipeline stages

### 1. Ingest

**Modules**
- `src.ingest.loader`
- `src.ingest.normalize`
- `src.ingest.chunk`
- `src.ingest.manifest`

**Responsibility**
- read raw source files
- assign source IDs and roles
- normalize text
- chunk into bounded units with provenance

**Inputs**
- `data/raw/source_manifest.yaml`
- source files in `data/raw/`

**Outputs**
- `normalized_chunks.jsonl`
- trace entry for ingest stage

### 2. Extract

**Modules**
- `src.extract.prompt_loader`
- `src.extract.adapter`
- `src.extract.parser`
- `src.extract.extractor`

**Responsibility**
- call GPT-5.4 through a thin adapter
- extract candidate skills, objectives, misconceptions, evidence, assets
- require source-grounded refs and coarse confidence

**Outputs**
- `candidate_objects.json`
- trace entry for extraction stage
- raw prompt/response logs if enabled

### 3. Graph build

**Modules**
- `src.graph.ids`
- `src.graph.normalize`
- `src.graph.dedupe`
- `src.graph.build`
- `src.graph.integrity`

**Responsibility**
- normalize labels
- merge duplicates
- assign stable IDs
- attach references
- build graph + object links
- run structural validation

**Outputs**
- `graph_draft.json`
- `assets_draft.json`
- integrity report embedded in trace

### 4. Critique

**Modules**
- `src.critique.deterministic`
- `src.critique.llm_critic`
- `src.critique.issue_builder`

**Responsibility**
- compute deterministic gaps first
- let the model synthesize human-readable issues and proposed actions
- classify each issue as safe-to-repair or needs oracle

**Outputs**
- `critique.json`

### 5. Safe auto-repair

**Modules**
- `src.critique.repair`

**Responsibility**
- apply only low-risk fixes:
  - attach missing refs
  - create obvious explanation/glossary/remediation stubs
  - relabel edge type
  - mark low confidence explicitly
  - dedupe near-identical entities

**Outputs**
- updated `graph_draft.json`
- updated `assets_draft.json`
- `repair_log.json`

### 6. Clarification

**Modules**
- `src.clarify.questions`
- `src.clarify.oracle`

**Responsibility**
- compress unresolved issues into <= 5 questions
- load oracle answers from YAML
- validate answer structure

**Outputs**
- `clarification_questions.json`
- parsed oracle answers object

### 7. Update

**Modules**
- `src.update.patcher`
- `src.update.confidence`
- `src.update.issue_status`

**Responsibility**
- apply deterministic patches based on oracle answers
- update confidence markers
- close or downgrade issues
- preserve diffable before/after artifacts

**Outputs**
- `graph_final.json`
- `assets_final.json`
- `critique_final.json`
- `oracle_answers_applied.json`

### 8. Export

**Modules**
- `src.export.bundle`
- `src.export.summary`

**Responsibility**
- write final export bundle
- validate bundle completeness
- create summary metrics and manifests

**Outputs**
- `profiles.json`
- `trace.json`
- `export_summary.yaml`

### 9. Evaluation

**Modules**
- `src.eval.matching`
- `src.eval.metrics`
- `src.eval.compare`
- `src.eval.report`

**Responsibility**
- compute primary no-gold working-system evaluation
- optionally compare draft and final artifacts against gold in reference mode
- produce a compact evaluation report that separates primary vs reference logic

**Outputs**
- `eval_report.json`
- optional `eval_report.md`

## Package layout

### Docs / source-of-truth
- `PROJECT_BRIEF.md`
- `OBJECT_MODEL.md`
- `EVAL_SPEC.md`
- `BUILD_PLAN.md`
- `docs/decisions.md`

### Machine-readable contracts
- `schemas/*.json`
- `data/gold/domain_config.yaml`
- `data/raw/source_manifest.yaml`

### Executable code
- `src/`

### Fixtures and checks
- `tests/`

## Deterministic vs model-based responsibilities

### Deterministic truth layer

These are release-blocking and must never depend on model opinion:

- schemas
- unique ID generation
- reference integrity
- edge legality
- cycle detection
- objective/evidence/asset coverage counters
- bundle completeness
- issue closure bookkeeping
- export writing
- exact/normalized matching to gold

### Model-assisted layer

These may be helpful but are not trusted blindly:

- extracting candidate entities
- inferring reasonable objective wording
- critiquing pedagogical coverage gaps
- drafting clarification question wording
- drafting repair suggestions

## Artifact strategy

Every run writes to a new directory:

```text
data/runs/<run_id>/
```

Each stage writes both artifacts and trace metadata.

### Required run artifacts

- `ingestion_run.json`
- `normalized_chunks.jsonl`
- `candidate_objects.json`
- `graph_draft.json`
- `assets_draft.json`
- `critique.json`
- `repair_log.json`
- `clarification_questions.json`
- `oracle_answers_applied.json`
- `graph_final.json`
- `assets_final.json`
- `profiles.json`
- `critique_final.json`
- `trace.json`
- `export_summary.json`
- `eval_report.json`

## Stable ID strategy

IDs must be stable across deterministic reruns over the same normalized candidate set.

Suggested approach:

- normalize human labels to lowercase snake_case
- prefix by object type:
  - `sql_`
  - `obj_`
  - `mc_`
  - `ev_`
  - `asset_`
  - `crit_`
  - `cq_`
- if collisions remain, append deterministic numeric suffix based on sorted collision order

## Logging and traceability

`trace.json` stores stage-level start/end timestamps, inputs, outputs, warnings, and metrics.

Important rule:

- keep logs human-readable
- keep raw model output separate from normalized typed output
- make every patch attributable to either:
  - deterministic repair rule
  - oracle answer
  - explicit manual override

## Failure handling

### Fail fast

- schema parse failure
- duplicate IDs after normalization
- broken references
- illegal prerequisite cycle
- invalid export bundle

### Continue with warning

- low-confidence extraction
- missing optional asset coverage
- ambiguous wording that can be escalated
- duplicate source chunks

## Explicitly deferred from v0

- live SQL execution for assessment
- PDF OCR
- DB-backed artifact storage
- asynchronous job orchestration
- active learning / online experimentation
- automatic curriculum synthesis beyond the bounded slice
- enterprise tenant isolation modes
