# EVAL_SPEC

## Unit under test

A prototype that:

1. ingests raw SQL learning materials
2. extracts candidate skills, objectives, misconceptions, mastery evidence, and assets
3. builds a draft learning graph
4. critiques graph quality and coverage
5. auto-repairs safe issues
6. generates clarification questions
7. applies oracle answers
8. updates the graph
9. exports a final bundle
10. compares final artifacts against a gold pack

## Bounded domain

Single-table SQL basics only:

- table / row / column mental model
- `SELECT`
- `FROM`
- `WHERE`
- `ORDER BY`
- `LIMIT`
- `COUNT / SUM / AVG`
- `GROUP BY` basics

Out of scope:

- joins
- subqueries
- window functions
- DDL / DML
- SQL optimization
- learner runtime behavior
- long-term learning memory

## Eval goals

Decide whether the prototype is already good enough to be called:

- structurally correct
- coverage-aware
- critique-capable
- clarification-efficient
- traceable
- recoverable under ablation
- close enough to gold to be useful

## Deterministic release gates

These are mandatory:

- 100% schema-valid exports
- 100% referential integrity
- 0 illegal prerequisite cycles
- 0 missing required top-level export files
- 0 unresolved broken references after update/export
- 0 out-of-scope final skill nodes

## Core eval axes

### A. Ingestion correctness
Did the system extract the right learning objects from raw materials?

### B. Graph integrity
Is the graph structurally valid and pedagogically coherent?

### C. Critique quality
Does the critic find real gaps and avoid noisy false alarms?

### D. Clarification quality
Does the system ask high-value questions that actually reduce uncertainty?

### E. Gold alignment
How close is the final reconstructed package to the gold one?

### F. Ablation recovery
When materials are incomplete, does the system repair what is safe and escalate what is not?

## Failure taxonomy

### Extraction failures
- `EXT_MISSED_SKILL`
- `EXT_MISSED_OBJECTIVE`
- `EXT_MISSED_MISCONCEPTION`
- `EXT_WRONG_ASSET_TYPE`
- `EXT_DUPLICATE_ENTITY`
- `EXT_OUT_OF_SCOPE_ENTITY`

### Graph construction failures
- `GRAPH_ORPHAN_NODE`
- `GRAPH_BAD_PREREQ_DIRECTION`
- `GRAPH_MISSING_PREREQ`
- `GRAPH_INVALID_CYCLE`
- `GRAPH_OBJECTIVE_SKILL_MISMATCH`

### Critique failures
- `CRIT_MISSED_MAJOR_GAP`
- `CRIT_FALSE_ALARM`
- `CRIT_LOW_VALUE_ISSUE`
- `CRIT_NON_ACTIONABLE`

### Clarification failures
- `CLAR_REDUNDANT_QUESTION`
- `CLAR_LOW_VALUE_QUESTION`
- `CLAR_MISSED_CRITICAL_QUESTION`
- `CLAR_BAD_ANSWER_INTEGRATION`

### Update failures
- `UPD_WRONG_TARGET`
- `UPD_CONFIDENCE_NOT_UPDATED`
- `UPD_FALSE_RESOLUTION`
- `UPD_CONTRADICTION_INTRODUCED`

### Export failures
- `EXP_SCHEMA_INVALID`
- `EXP_MISSING_REQUIRED_FIELD`
- `EXP_ID_INSTABILITY`
- `EXP_MISSING_PROVENANCE`

## Deterministic validation suite

### Structural validity
Must hold:

- all objects validate against JSON Schema
- all IDs are unique
- all references resolve
- no illegal edge types
- no orphan critical objects
- export schema valid

### Prerequisite integrity
Must hold:

- correct edge direction
- no prerequisite cycles
- `sql_group_by` does not appear without table model + aggregates support
- `sql_where` is available before or alongside higher-order row-level objectives

### Coverage completeness
Must hold:

- each in-scope objective has >= 1 teaching asset
- each objective has >= 1 evidence item
- each core skill has >= 1 teaching asset
- high-severity misconception families have >= 1 remediation asset
- missing coverage is surfaced explicitly, not silently

### Bundle completeness
Must hold:

- graph file present
- asset file present
- profile file present
- critique file present
- trace file present
- summary file present

## Gold comparison metrics

### Headline metrics
- `node_f1`
- `edge_f1`
- `critical_objective_recall`
- `critical_misconception_recall`
- `mastery_evidence_coverage`
- `prerequisite_direction_error_count`
- `export_completeness_score`

### Supporting metrics
- node precision / recall by object type
- edge precision / recall by edge family
- misconception family coverage parity
- objective coverage parity
- asset coverage parity by core skill
- unresolved ambiguity count
- overconfidence count on wrong items

## Critique evaluation

### Issue precision
`true_positive_issues / all_flagged_issues`

### Issue recall
`caught_gold_issues / all_gold_issues`

### Major-gap recall
`caught_major_gold_issues / all_major_gold_issues`

### False alarm rate
`invalid_flagged_issues / all_flagged_issues`

### Actionability score
Human-scored 1–5:
- understandable
- localized
- plausible next action

## Clarification evaluation

### Metrics
- `clarification_precision`
- `high_value_question_rate`
- `question_budget`
- `uncertainty_reduction`
- `graph_improvement_after_answer`
- `redundant_question_rate`

### Good clarification in v0 means
- low question count
- high value per question
- concrete wording
- visible graph improvement after oracle answers

## Ablation suite

Seed at least these missing-information scenarios:

1. one prerequisite relation removed
2. one misconception family removed
3. one `GROUP BY` worked example removed
4. one mastery evidence definition removed
5. one depth boundary removed
6. one `LIMIT + ORDER BY` clarification removed

For each ablation, evaluate:

1. Did the system notice the gap?
2. Did it auto-repair safe parts?
3. Did it avoid unsupported high-confidence invention?
4. Did it escalate when needed?
5. Did the graph improve after oracle answers?

## Recommended v0 thresholds

### Gold reconstruction
- `critical_objective_recall >= 0.90`
- `critical_misconception_recall >= 0.85`
- `node_f1 >= 0.80`
- `edge_f1 >= 0.72`
- `mastery_evidence_coverage >= 0.85`
- `prerequisite_direction_error_count <= 1`

### Critique
- `major_gap_recall >= 0.80`
- `issue_precision >= 0.65`
- `false_alarm_rate <= 0.35`
- mean actionability `>= 3.5 / 5`

### Clarification
- mean question value `>= 4.0 / 5`
- redundant question rate `<= 0.20`
- question count within one-round budget
- graph quality improves after oracle answers in >= 75% of true-ambiguity runs

### Ablation recovery
- safe auto-recovery succeeds in >= 70% of expected-safe cases
- unsafe missing info is escalated instead of hallucinated in >= 90% of cases

## Test matrix

| Eval area | Test type | Example condition | Primary check | Secondary check |
|---|---|---|---|---|
| Extraction | Gold reconstruction | Full raw pack | node precision/recall | reviewer sample |
| Extraction | Scope boundary | Raw pack with irrelevant SQL note | out-of-scope suppression | false positive rate |
| Graph | Structural validity | Draft graph export | schema + refs | orphan count |
| Graph | Prereq integrity | Missing/perturbed edges | cycle + direction checks | edge recall |
| Coverage | Objective coverage | Raw pack missing exercise source | objective-to-asset coverage | critique detection |
| Coverage | Misconception coverage | misconception source ablated | family coverage | clarification trigger |
| Coverage | Mastery evidence | evidence source missing | objective-evidence completeness | critic actionability |
| Critique | Known-gap pack | Draft graph with seeded issues | issue precision/recall | major-gap recall |
| Critique | Noise resistance | Clean near-gold graph | false alarm rate | low-value issue rate |
| Clarification | Ambiguous depth | `GROUP BY` boundary removed | question necessity/value | graph improvement |
| Clarification | Redundancy | Answer inferable from source | redundant question rate | question budget |
| Update | Oracle apply | gold oracle answers | issue closure correctness | contradiction count |
| Export | Stability | repeated run same inputs | ID stability | export parity |
| Ablation | Missing prerequisite | one edge removed | repair or escalation correctness | confidence handling |
| Ablation | Missing misconception | family removed | critic detection | clarification quality |
| Ablation | Missing worked example | `GROUP BY` example removed | coverage gap detection | non-hallucination |
| End-to-end | Full run | raw pack + oracle | final graph score | export completeness |

## Blocker-level failures

Any of these fail the run:

- invalid export
- broken graph integrity
- major prerequisite corruption
- missing critical objectives from final package
- missing major misconception family without escalation
- critic repeatedly misses major gaps
- clarification loop asks noisy low-value questions and misses the real ambiguity
- unsupported structure is added with unjustified high confidence

## Acceptable in v0

- imperfect recall on minor assets
- some extra low-confidence nodes
- some minor critique false alarms
- coarse confidence calibration
- lexical rather than deep semantic matching in baseline eval
