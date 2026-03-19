# Open Questions

These questions should be answered explicitly by a human owner before the repo is considered stable, even if coding can start with the default assumption.

| ID | Question | Default for v0 | Why it matters | Needed by |
|---|---|---|---|---|
| OQ-01 | What is the canonical sample table schema? | `employees` table with department, salary, hire_date-like mix | Affects examples, exercises, evidence, and gold matching | Phase 2 |
| OQ-02 | Should `sql_query_shape` remain an explicit skill or be folded into `sql_select_from` for MVP? | Keep explicit | Changes graph size and prerequisite structure | Phase 3 |
| OQ-03 | Exact `GROUP BY` depth boundary: one grouping column only, but are multiple selected non-aggregated columns ever allowed? | No, one grouping column only | Affects scope, critique, and oracle questions | Phase 3 |
| OQ-04 | Do explanation/glossary/remediation stubs count toward coverage? | Yes for weak teaching coverage, no for mastery coverage | Prevents inflated asset metrics | Phase 4 |
| OQ-05 | How much semantic matching is acceptable in v0 eval? | exact ID first, normalized label fallback, no LLM judge | Affects node/edge F1 and reproducibility | Phase 6 |
| OQ-06 | Should raw model prompts/responses be stored by default? | Store in run dir behind flag | Trade-off between reproducibility and noise/privacy | Phase 3 |
| OQ-07 | Is PDF input always pre-extracted text in this prototype? | Yes | Avoids OCR and PDF parser complexity | Phase 2 |
| OQ-08 | Which SQL dialect should examples assume? | ANSI-ish generic single-table SQL | Prevents syntax drift in examples | Phase 2 |
| OQ-09 | Is `COUNT(column)` vs `COUNT(*)` required as an explicit misconception in gold? | Yes | Important misconception coverage and evidence design | Phase 3 |
| OQ-10 | Are learner profiles first-class export artifacts in v0 or static config only? | Export them as `profiles.json` | Helps downstream interface stability | Phase 6 |
| OQ-11 | Do we want a small SQL parser/checker later in v0.1? | No, defer | Avoids accidental runtime/assessment scope expansion | Deferred |
| OQ-12 | What exact acceptance thresholds are release blockers vs aspirational? | Use values in `EVAL_SPEC.md` as target gates | Needed for demo/readout clarity | Phase 6 |

## Questions that block coding the least

These can be implemented with the defaults above and revisited later:

- OQ-02
- OQ-04
- OQ-05
- OQ-06
- OQ-10

## Questions that most affect artifact quality

These should be answered early:

- OQ-01
- OQ-03
- OQ-08
- OQ-09
