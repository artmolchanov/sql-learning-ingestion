# Process Walkthrough v2: run_demo_ablation_0002

Need help reading this report? See the companion guide at [reading_guide.md](/Users/marty/Documents/sql-learning-ingestion-v0/data/reports/process_walkthrough_run_demo_ablation_0002_v2/reading_guide.md).

## 1. Executive Overview

This report walks through one bounded SQL ingestion run as a transformation process.

The run covers a single-table SQL v0 slice with these skills:
- `sql_table_model`
- `sql_select_from`
- `sql_where`
- `sql_order_by`
- `sql_limit`
- `sql_aggregates`
- `sql_group_by`

The pipeline is trying to turn partial, ablated course materials into a canonical learning graph with explicit objectives, misconceptions, evidence, assets, and prerequisite relations.

What to pay attention to:
- how the graph evolves from draft to repaired to final
- how critique converts hidden gaps into explicit issues
- how one clarification question is replayed through three simulated SME personas
- why confirming `edge_sql_order_by_to_sql_limit` is not the same as proving source provenance for `sql_limit`

Important note on trace sources:
- the stage history comes from `run_demo_ablation_0002`
- the richer persona dialogue below uses an explanatory replay based on the same bounded question and the same deterministic acceptance rules
- that replay is for explanation only; it is not presented as the original historical wording of the run

## 2. What “Trust” Means Here

Trust here does not mean "the model sounded plausible."

It means the system is justified in keeping a graph object or claim at a given confidence level based on:
- direct source support
- explicit bounded confirmation
- deterministic validation

Running example:
- `sql_limit` ends the run at `confidence=high` in `graph_final.json`
- `sql_limit` has no direct `source_refs`
- the graph also carries a low-confidence warning mark saying its support is weak
- that is why the strict trust interpretation still blocks launch

By contrast:
- `edge_sql_order_by_to_sql_limit` can receive `oracle_confirmed`
- that is a scoped confirmation about one relation
- it does not retroactively prove that `sql_limit` itself is source-supported

That distinction is the core trust boundary in this prototype.

## 3. Pipeline Timeline

| Stage | Purpose | Main Input | Main Output | Concrete Example |
|---|---|---|---|---|
| ingest | load bounded raw source pack | `source_manifest.yaml` + raw files | `normalized_chunks.jsonl`, `ingestion_run.json` | 6 sources became 6 normalized chunks |
| normalize | make raw text deterministic | raw files | normalized chunk text | whitespace and line endings were normalized before graph work |
| build draft graph | assemble initial structured graph | normalized chunks + seeded candidate bundle | `graph_draft.json`, `assets_draft.json` | `sql_limit` exists, but no `order_by -> limit` edge yet |
| critique | surface missing structure, coverage gaps, uncertainty | draft graph + assets | `critique.json` | `crit_010` flags a missing prerequisite between `sql_order_by` and `sql_limit` |
| auto-repair | apply safe low-risk fixes only | draft graph + critique | `repair_log.json`, repaired artifacts | low-confidence mark added to `sql_limit`; `group_by` gets two stub assets |
| generate clarification pack | compress unresolved ambiguity into a small question set | repaired graph + critique | `clarification_questions.json` | `cq_missing_prereq_sql_order_by_sql_limit` is generated |
| simulated SME answers | answer one bounded question in natural language | same clarification question + bounded context | explanatory replay trace | the same question gets three different human-like answer styles |
| interpret answer | map raw answer to a candidate bounded update | raw persona answer | interpreted proposal | accepted cases resolve to one scoped prerequisite update |
| deterministic validation | decide if the interpreted answer is usable | interpreted proposal + question scope | accepted or rejected proposal | `uncertain_sme` is rejected even though the answer sounds plausible |
| apply patch or reject | change the graph only if the update is valid | accepted proposal | changed edge or no patch | accepted cases can justify `oracle_confirmed` on the edge only |
| final graph | record actual run output | original oracle answers + update pass | `graph_final.json`, `assets_final.json`, `critique_final.json` | final run adds 3 prerequisite edges and closes 4 issues |
| release interpretation | read final artifacts under trust modes | final graph + reconciliation mode | strict vs safe outcome | strict stays blocked; safe demotes unsupported `sql_limit` confidence and launches |

## 4. Graph Snapshots

### Draft Graph

Counts from `visual_graph_draft.json`:
- nodes: `31`
- edges: `4`
- issues: `11`
- unresolved blocking issues: `3`
- low-confidence count: `1`

Key skills:
- `sql_table_model`
- `sql_select_from`
- `sql_where`
- `sql_order_by`
- `sql_limit`
- `sql_aggregates`
- `sql_group_by`

Key prerequisite edges:
- `edge_sql_table_model_to_sql_select_from`
- `edge_sql_select_from_to_sql_where`
- `edge_sql_select_from_to_sql_order_by`
- `edge_sql_select_from_to_sql_aggregates`

Key unresolved issues:
- `crit_009`: missing prerequisite for `sql_aggregates -> sql_group_by`
- `crit_010`: missing prerequisite for `sql_order_by -> sql_limit`
- `crit_011`: missing prerequisite for `sql_table_model -> sql_group_by`
- `crit_004`: low-confidence issue on `sql_limit`

Support note:
- `sql_limit` already appears at `confidence=high`
- it has no direct `source_refs`

### Post-Critique State

The graph structure is still draft-sized, but `critique.json` makes the hidden uncertainty visible.

Key issue signals:
- structural ambiguity becomes explicit through the three missing-prerequisite issues
- pedagogical coverage gaps become explicit through `asset_gap`
- unsupported confidence becomes explicit through the low-confidence issue on `sql_limit`

The main change here is not graph shape. The change is inspectability.

### Post-Auto-Repair State

Counts from `visual_graph_repaired.json`:
- nodes: `33`
- edges: `4`
- issues: `11`
- repaired placeholder count: `2`
- low-confidence count: `2`

Changed objects:
- `sql_limit` receives an explicit low-confidence warning mark
- `group_by` objective receives an explanation stub asset
- a `group_by` misconception receives a remediation stub asset

What did not change:
- no new prerequisite edges were invented
- the missing prerequisite issues stayed unresolved

Why that matters:
- safe repair made the artifact state more honest
- it did not silently convert ambiguity into truth

### Post-Clarification State

Question pack generated:
- `4` questions total
- `3` missing-prerequisite questions
- `1` depth-choice question

Focused question for this walkthrough:
- `cq_missing_prereq_sql_order_by_sql_limit`

What it tries to resolve:
- should `sql_order_by` be an explicit prerequisite for `sql_limit` in bounded v0?

Why this question is useful:
- it can change one specific edge claim
- it cannot prove that the `sql_limit` node itself is source-supported

### Final Graph

Counts from `visual_graph_final.json`:
- nodes: `33`
- edges: `7`
- issues: `11`
- unresolved blocking issues: `0`
- unresolved warnings: `6`
- low-confidence count: `1`

Main graph changes:
- added `edge_sql_aggregates_to_sql_group_by`
- added `edge_sql_order_by_to_sql_limit`
- added `edge_sql_table_model_to_sql_group_by`
- updated `sql_group_by.depth_level` to `working`

What remains unresolved:
- several medium-severity misconception / asset-gap warnings
- trust interpretation still depends on mode because `sql_limit` remains unsupported at `high`

## 5. Clarification Question Focus

Selected question:
- `cq_missing_prereq_sql_order_by_sql_limit`

Why this question was selected:
- it is the highest-value clarification target closest to the trust example
- it resolves a concrete structural claim
- it is ideal for showing the difference between edge confirmation and node provenance

The claim under review:
- whether the graph should contain a prerequisite relation from `sql_order_by` to `sql_limit`

Why it can affect the edge but not prove the node:
- the question is about relation direction and strength
- even a perfect answer only authorizes the edge claim
- it does not add direct `source_refs` to `sql_limit`

## 6. Three Simulated SME Persona Blocks

These persona blocks use an explanatory replay based on the same bounded question and the same deterministic acceptance rules. They are display-oriented replays, not new run truth.

### clear_sme

Persona profile:
- concise, confident, direct, and mostly patch-shaped

Question:
- Should skill `order by`, skill `limit` have an explicit prerequisite relation in v0? If yes, confirm the direction and strength.

Mini dialogue transcript:
- system: "Should skill `order by`, skill `limit` have an explicit prerequisite relation in v0? If yes, confirm the direction and strength."
- clear_sme: "Yes — add a hard prerequisite: sql_limit should require sql_order_by (sql_limit -> sql_order_by)."
- clear_sme: "Bounded v0 decision: make this a hard prerequisite because LIMIT examples in v0 must pair with ORDER BY."

Interpreted structured proposal:
- specific enough: `yes`
- update:
  - `action=ensure`
  - `from_skill_id=sql_order_by`
  - `to_skill_id=sql_limit`
  - `relation_type=hard_prereq`

Deterministic validation verdict:
- accepted: `yes`
- follow-up needed: `no`
- oracle_confirmed allowed: `yes`
- reason: interpreted proposal is in-scope, specific, and schema-valid

Graph effect:
- bounded prerequisite update can be accepted
- this supports `oracle_confirmed` for `edge_sql_order_by_to_sql_limit`
- it does not add provenance to `sql_limit`

What this teaches us:
- the easiest answer to validate is the one that lands directly inside the updater schema without overclaiming

### messy_sme

Persona profile:
- knowledgeable, natural, slightly meandering, still concrete enough to recover one bounded decision

Question:
- same bounded prerequisite question as above

Mini dialogue transcript:
- system: "Should skill `order by`, skill `limit` have an explicit prerequisite relation in v0? If yes, confirm the direction and strength."
- messy_sme: "Hm — yeah, I’d say make ORDER BY a prerequisite for LIMIT in v0, with ORDER BY -> LIMIT, but mark it as a soft prerequisite."
- messy_sme: "It’s mostly a pedagogical choice: LIMIT makes more sense once the learner has seen how result ordering works, even if the syntax technically exists on its own."
- messy_sme: "So I wouldn’t block the concept completely, but for this slice I’d still encode the dependency."

Interpreted structured proposal:
- specific enough: `yes`
- update:
  - `action=ensure`
  - `from_skill_id=sql_order_by`
  - `to_skill_id=sql_limit`
  - `relation_type=soft_prereq`

Deterministic validation verdict:
- accepted: `yes`
- follow-up needed: `no`
- oracle_confirmed allowed: `yes`
- reason: natural language still resolves to one in-scope bounded prerequisite update

Graph effect:
- one scoped prerequisite edge can be accepted
- confidence improvement applies only to the edge claim
- `sql_limit` node provenance is still unchanged

What this teaches us:
- human-like messiness is acceptable as long as the interpreted update is still scoped, specific, and structurally valid

### uncertain_sme

Persona profile:
- thoughtful and domain-aware, but hedged enough that the bounded updater cannot safely consume the result

Question:
- same bounded prerequisite question as above

Mini dialogue transcript:
- system: "Should skill `order by`, skill `limit` have an explicit prerequisite relation in v0? If yes, confirm the direction and strength."
- uncertain_sme: "Yes — add a soft prerequisite from sql_limit to sql_order_by (sql_limit should require familiarity with order by)."
- uncertain_sme: "LIMIT can work without ORDER BY, but examples without ORDER BY produce unstable ordering, so it depends on whether you want to enforce stable-result examples."
- uncertain_sme: "For an intro curriculum a soft prerequisite is appropriate."

Interpreted structured proposal:
- specific enough: `yes`
- candidate answer stays nested in a looser schema:
  - `relation=prerequisite`
  - `strength=soft`
  - `direction.from=sql_limit`
  - `direction.to=sql_order_by`

Deterministic validation verdict:
- accepted: `no`
- follow-up needed: `no`
- oracle_confirmed allowed: `no`
- reason: missing bounded prerequisite update fields required by the deterministic updater

Graph effect:
- no patch applied
- no confidence change
- no provenance added

What this teaches us:
- sounding intelligent is not enough; the system still rejects answers that do not land in the accepted bounded update shape

## 7. Persona Comparison Table

| Persona | Answer Style | Raw Answer Quality | Interpreted as Specific? | Accepted? | oracle_confirmed Allowed? | Graph Effect | What This Teaches Us |
|---|---|---|---:|---:|---:|---|---|
| `clear_sme` | direct and patch-like | strong | yes | yes | yes | edge can be confirmed | the cleanest path is a scoped explicit answer |
| `messy_sme` | natural, meandering, still competent | strong | yes | yes | yes | edge can be confirmed | human-like phrasing is fine if one bounded decision is still recoverable |
| `uncertain_sme` | hedged and structurally loose | mixed | yes | no | no | no graph change | plausibility is not enough without deterministic patchability |

## 8. Before / After Object Focus

### `sql_limit`

Where it first appears:
- `graph_draft.json`

What changes across stages:
- draft: present as a skill node at `confidence=high`
- repaired: gets a low-confidence warning mark for weak source support
- final: still high confidence, still no direct `source_refs`

What gets confirmed:
- nothing about direct node provenance

What remains unresolved:
- strict mode still treats it as an unsupported high-confidence node

Final interpretation:
- `sql_limit` remains the core example of why a structurally coherent node is not automatically a trusted one

### `edge_sql_order_by_to_sql_limit`

Where it first appears:
- added in `graph_final.json`

What changes across stages:
- draft: absent
- repaired: absent
- final: present with `confidence=high`

What gets confirmed:
- the relation itself can be explicitly confirmed through bounded clarification

What remains unresolved:
- edge confirmation does not prove node-level source support for `sql_limit`

Final interpretation:
- this is the clearest example of a claim the system can recover through clarification without overstating what has been proven

## 9. Final Interpretation

The run ends in three useful readings:
- strict interpretation: structurally strong, but still blocked by unsupported high confidence on `sql_limit`
- safe-demote interpretation: operationally launchable without inventing provenance
- clarification interpretation: bounded human-style clarification can validly confirm the `order_by -> limit` edge, but it still cannot prove `sql_limit` itself is source-supported

That is the intended boundary.
