# data/gold

This directory contains the **reference pack** used for evaluation.

The gold pack should represent the best available bounded-SQL representation for v0. It is the evaluator's source of truth, not the ingestion pipeline's source of truth.

## Required files

- `domain_config.yaml` — scope and target depth
- `sample_table_schema.md` — canonical one-table schema and sample rows
- `expert_notes_full.md` — complete expert teaching notes
- `lesson_outline_full.md` — ideal sequence and rationale
- `exercises_full.md` — exercises and expected answers/rubrics
- `misconceptions_gold.yaml` — gold misconception inventory
- `graph_gold.json` — reference graph objects
- `assets_gold.json` — reference asset pack
- `oracle_answers_gold.yaml` — reference oracle answers for hidden ambiguity cases
- `comparison_expectations.yaml` — acceptable misses and scoring notes

## Rules

1. Gold should stay within the bounded single-table SQL scope.
2. Gold IDs should be stable and human-readable.
3. Gold may be richer than the reconstructed output, but critical objects must be explicit.
4. Every critical skill should have:
   - at least one objective
   - at least one evidence item
   - at least one teaching asset
5. Every major misconception family should be explicit.
6. Gold should include the intended `GROUP BY` depth decision.

## Important separation

Do not use files in `data/gold/` during ingestion, critique, repair, or update.

Only `src.eval.*` may read this directory.
