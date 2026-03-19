# OBJECT_MODEL

## Modeling principles

1. **Typed objects, not blobs**
2. **Stable IDs**
3. **Explicit references**
4. **Coarse confidence**
5. **Source provenance**
6. **Diffable JSON artifacts**

## ID conventions

| Object type | Prefix | Example |
|---|---|---|
| Learner profile | `lp_` | `lp_beginner` |
| Skill node | `sql_` | `sql_where` |
| Prerequisite edge | `edge_` | `edge_select_to_where` |
| Learning objective | `obj_` | `obj_where_01` |
| Misconception | `mc_` | `mc_limit_without_order` |
| Mastery evidence | `ev_` | `ev_where_write` |
| Learning asset | `asset_` | `asset_expl_where_01` |
| Critique issue | `crit_` | `crit_014` |
| Clarification question | `cq_` | `cq_groupby_depth` |
| Run | `run_` | `run_0001` |

## Core object graph

```text
LearnerGoalProfile
  -> target_skills [SkillNode]

SkillNode
  -> objective_ids [LearningObjective]
  -> misconception_ids [Misconception]
  -> asset_ids [LearningAsset]

PrerequisiteEdge
  SkillNode -> SkillNode

LearningObjective
  -> skill_id [SkillNode]
  -> evidence_ids [MasteryEvidence]
  -> asset coverage expected

Misconception
  -> skill_id [SkillNode]
  -> remediation assets expected

MasteryEvidence
  -> skill_id [SkillNode]
  -> objective_ids [LearningObjective]

LearningAsset
  -> skill_ids [SkillNode]
  -> objective_ids [LearningObjective]
  -> misconception_ids [Misconception]

CritiqueIssue
  -> target_object_ids [any object]
  -> linked_question_id [ClarificationQuestion]

ClarificationQuestion
  -> issue_id [CritiqueIssue]

GraphConfidence
  -> object_id [any object]
```

## Object definitions

### LearnerGoalProfile

Represents one entry route assumption for downstream use.

Required:
- `profile_id`
- `name` in `{beginner, partial_familiarity, refresher}`
- `goal_statement`
- `assumed_known_skills`
- `target_skills`
- `priority_misconceptions`

Optional:
- `skip_rules`
- `preferred_asset_mix`
- `notes`

### SkillNode

Atomic or near-atomic capability in the bounded SQL graph.

Required:
- `skill_id`
- `name`
- `description`
- `category` in `{concept, procedure, composition}`
- `depth_level` in `{intro, working, reinforcement}`
- `status` in `{draft, reviewed, locked}`
- `confidence` in `{high, medium, low}`

Optional:
- `aliases`
- `source_refs`
- `objective_ids`
- `asset_ids`
- `misconception_ids`
- `notes`

### PrerequisiteEdge

Explicit dependency between two skills.

Required:
- `edge_id`
- `from_skill_id`
- `to_skill_id`
- `relation_type` in `{hard_prereq, soft_prereq, recommended_before}`
- `rationale`
- `confidence`

Optional:
- `source_refs`
- `review_status`

### LearningObjective

Observable statement of learner capability.

Required:
- `objective_id`
- `skill_id`
- `statement`
- `cognitive_level` in `{identify, explain, apply, debug}`
- `evidence_ids`

Optional:
- `examples`
- `constraints`
- `priority`

### Misconception

Common wrong belief or faulty pattern linked to a skill.

Required:
- `misconception_id`
- `skill_id`
- `label`
- `description`
- `severity` in `{low, medium, high}`
- `repair_strategy`

Optional:
- `trigger_patterns`
- `example_wrong_answer`
- `example_fix`
- `confidence`

### MasteryEvidence

Definition of what counts as sufficient evidence of skill mastery.

Required:
- `evidence_id`
- `skill_id`
- `evidence_type` in `{write_query, interpret_result, debug_query, choose_query}`
- `rubric`
- `pass_criteria`

Optional:
- `objective_ids`
- `checker_type`
- `example_prompts`
- `notes`

> v0 adds optional `objective_ids` to make deterministic completeness checks easier and less ambiguous.

### LearningAsset

Explanation or practice artifact aligned to one or more skills/objectives.

Required:
- `asset_id`
- `asset_type` in `{explanation, worked_example, exercise, hint_ladder, remediation_snippet, check_for_understanding, mini_assessment, glossary_note}`
- `title`
- `skill_ids`
- `objective_ids`
- `body`
- `source_origin` in `{authored, extracted, generated, repaired}`
- `status` in `{draft, reviewed, locked}`

Optional:
- `difficulty`
- `prereq_skill_ids`
- `misconception_ids`
- `quality_notes`
- `confidence`

### CritiqueIssue

Typed issue discovered in graph, asset pack, or uncertainty handling.

Required:
- `issue_id`
- `issue_type`
- `severity`
- `description`
- `target_object_ids`
- `proposed_action`
- `auto_repairable`

Optional:
- `evidence`
- `linked_question_id`
- `status`

### ClarificationQuestion

Targeted oracle question that resolves unresolved uncertainty.

Required:
- `question_id`
- `issue_id`
- `question_text`
- `question_type` in `{missing_concept, missing_prereq, missing_example, depth_choice, misconception_check, conflict_resolution}`
- `why_needed`
- `blocking_level` in `{blocking, important, nice_to_have}`

Optional:
- `suggested_answers`
- `target_object_ids`
- `oracle_answer`

### GraphConfidence

Coarse uncertainty annotation.

Required:
- `object_type`
- `object_id`
- `confidence` in `{high, medium, low}`
- `reason_codes`

Reason codes:
- `direct_source_support`
- `inferred_from_structure`
- `weak_source_support`
- `conflicting_sources`
- `missing_example_support`
- `oracle_confirmed`

### IngestionRun

Top-level reproducibility and status record.

Required:
- `run_id`
- `domain_id`
- `source_pack_id`
- `model_config`
- `started_at`
- `ended_at`
- `input_manifest`
- `output_manifest`
- `status`

Optional:
- `parent_run_id`
- `clarification_round_count`
- `summary_metrics`
- `notes`

## Canonical bounded graph for v0

Core skills:

1. `sql_table_model`
2. `sql_query_shape`
3. `sql_select_from`
4. `sql_where`
5. `sql_order_by`
6. `sql_limit`
7. `sql_aggregates`
8. `sql_group_by`
9. `sql_compose_basic_query`
10. `sql_compose_summary_query`

Core prerequisite edges:

- `sql_table_model -> sql_query_shape`
- `sql_query_shape -> sql_select_from`
- `sql_select_from -> sql_where`
- `sql_select_from -> sql_order_by`
- `sql_select_from -> sql_limit`
- `sql_select_from -> sql_aggregates`
- `sql_aggregates -> sql_group_by`
- `sql_where -> sql_compose_basic_query`
- `sql_order_by -> sql_compose_basic_query`
- `sql_limit -> sql_compose_basic_query`
- `sql_group_by -> sql_compose_summary_query`
- `sql_aggregates -> sql_compose_summary_query`

## Object-level invariants

These must hold in code:

- every ID is unique within its artifact
- every reference points to an existing object
- no illegal prerequisite cycles
- every in-scope skill has at least one objective
- every objective has at least one evidence item
- every core skill has at least one teaching asset
- every high-severity misconception has at least one remediation asset or stub
- confidence markers must reference existing objects
- out-of-scope skills must never appear in final graph

## Allowed asset stub policy

For v0, stubs are allowed only for:

- explanation
- glossary_note
- remediation_snippet
- check_for_understanding

Stubs do **not** satisfy strong mastery coverage for:

- `exercise`
- `mini_assessment`
- mastery evidence

## Export bundle contract

### `graph.json`
Contains:
- skill nodes
- prerequisite edges
- objectives
- misconceptions
- mastery evidence
- confidence marks

### `assets.json`
Contains:
- aligned learning assets

### `profiles.json`
Contains:
- learner profiles

### `critique_final.json`
Contains:
- final issue list with statuses

### `trace.json`
Contains:
- stage logs and run metrics

### `export_summary.yaml`
Contains:
- counts
- coverage summary
- open issue summary
- file manifest
