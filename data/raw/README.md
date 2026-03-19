# data/raw

This directory contains the **ablated raw source pack** used by the ingestion pipeline.

These files should look like realistic teaching materials, not clean machine-readable gold artifacts.

## Required files

- `source_manifest.yaml`
- `expert_notes_raw.md`
- `lesson_slides_raw.md` or pre-extracted text
- `exercise_sheet_raw.md`
- `glossary_partial.md`
- `schema_note_raw.md`
- `ablation_plan.yaml`
- `oracle_hidden.yaml`

## Ablation policy

The raw pack should intentionally omit or weaken a few important pieces of information so the prototype has something real to critique and recover.

Recommended ablations:

- one prerequisite relation removed
- one misconception family removed
- one `GROUP BY` worked example removed
- one mastery evidence definition removed
- explicit `GROUP BY` depth boundary removed
- `LIMIT + ORDER BY` clarification removed

## Rules

1. Raw files must stay in the same bounded domain as gold.
2. Raw files should be incomplete in realistic ways, not random or broken.
3. `oracle_hidden.yaml` must never be read during draft ingestion.
4. The manifest should classify each source file by role and quality.
5. The ablation plan should explain what was removed and why.

## Suggested usage

- `src.ingest.*` reads the manifest and source files
- `src.clarify.oracle` reads `oracle_hidden.yaml` only after questions are generated
