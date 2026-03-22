# MIGRATION_NO_GOLD

## Current implementation summary

The repo already implements:

- deterministic ingestion and chunking
- seeded graph build
- deterministic critique and safe repair
- clarification/oracle update loop
- export bundle writing
- gold/reference comparison reports
- release checklist and visual exports

The pipeline spine remains unchanged in this migration.

## Current release/eval logic before this patch

Before the migration:

- `eval_run` required `--gold-dir`
- reports were centered on draft/repaired/final comparison against gold
- final release reporting still injected gold-oriented recall metrics into the checklist path
- primary success framing was still reconstruction-oriented

## Gaps relative to no-gold working mode

The old prototype could validate structure and compare to gold, but it did not have a primary working-system evaluator based on:

- deterministic structural integrity gates
- bounded required coverage without a full gold graph
- unsupported high-confidence control
- critique/clarification operational usefulness
- explicit handling of unavailable metrics

## What this migration adds

- `configs/required_items.yaml` as the bounded no-gold critical coverage registry
- `configs/eval_thresholds.yaml` for no-gold gate and score thresholds
- a primary no-gold evaluator with:
  - gate status (`pass | fail | indeterminate`)
  - GatePass
  - IWS in renormalized mode
  - metric provenance (`measured | approximated | unavailable`)
  - structural subcheck visibility
  - required misconception-family transparency
- optional rerun-stability comparison
- optional reference-mode gold comparison nested under `reference_eval`
- conservative `pedagogical_review_needed`

## What remains unchanged

- ingestion, graph build, critique, repair, clarification, update, export, trace, and visual export stages
- file-based run directories
- gold/reference matching code and tests
- optional lab/debug comparison against gold

## What becomes secondary / lab-only

Gold/reference comparison remains useful for:

- demos
- debugging regressions
- bounded benchmark checks

But it is no longer the primary release gate for the main working-system path.

## New primary release logic

Primary launchability is now based on:

- bundle validity
- explicit structural subchecks
- bounded required coverage
- unsupported high-confidence control
- export completeness
- unresolved blocking issues

IWS is computed only from available non-gating leaves and always reports:

- `iws_mode`
- `iws_metric_coverage`
- `missing_leaf_metrics`

Missing gate-critical checks do not silently pass. They produce:

- `gate_status = indeterminate`
- `launchable = false`

## Deterministic vs model-based vs human-reviewed boundaries

Deterministic:

- structural gates
- required coverage registry checks
- unsupported high-confidence detection
- export completeness
- release checklist
- IWS bookkeeping

Model-based:

- extraction
- critique synthesis
- clarification question generation

Human-reviewed / oracle:

- bounded clarification answers
- future review annotations for stronger critique precision

## Deferred items

- true human touch instrumentation by default
- explicit reviewer acceptance annotations
- richer rerun-stability harnesses
- fuller pedagogical risk evaluation beyond the conservative flag
- simulated SME free-form response parsing
