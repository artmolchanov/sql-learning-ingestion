# prompts

Prompt templates used by the model-assisted stages.

These prompts are **not** the primary source of truth for structure. The source of truth lives in:

- `PROJECT_BRIEF.md`
- `OBJECT_MODEL.md`
- `schemas/*.json`
- `EVAL_SPEC.md`
- `docs/decisions.md`

## Prompt files

- `extract_candidates.md` — extract typed candidate objects from normalized chunks
- `critique_graph.md` — synthesize critique issues from graph + deterministic findings
- `generate_questions.md` — compress unresolved issues into <= 5 clarification questions
- `apply_oracle_patch.md` — optional patch suggestion helper (deterministic patcher remains authoritative)

## Prompt design rules

1. Stay inside the bounded SQL scope.
2. Prefer omission + low confidence over unsupported invention.
3. Require source references wherever possible.
4. Output machine-parseable JSON only.
5. Never let the model decide structural validity by itself.
6. Never let the model count stub coverage as full mastery coverage.
7. If depth is ambiguous, escalate via a clarification question.

## Implementation notes

- Keep prompts provider-agnostic.
- Keep prompt variables explicit.
- Version prompts if behavior changes materially.
- Save raw prompt/response logs under the run directory when debugging.
