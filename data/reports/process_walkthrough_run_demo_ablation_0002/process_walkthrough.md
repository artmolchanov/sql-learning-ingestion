# Process Walkthrough: run_demo_ablation_0002

## 1. Executive Overview

This report walks through one bounded SQL ingestion run as a transformation process, not just as a final score.

The run covers a single-table SQL v0 slice with these skills:
- `sql_table_model`
- `sql_select_from`
- `sql_where`
- `sql_order_by`
- `sql_limit`
- `sql_aggregates`
- `sql_group_by`

The pipeline is trying to convert partial, ablated course materials into a canonical learning graph with explicit objectives, misconceptions, evidence, assets, and prerequisite relations.

What to pay attention to:
- how the graph changes from draft to repaired to final
- how critique turns missing structure into explicit issues
- how one clarification question gets replayed through three simulated SME personas
- why confirming `edge_sql_order_by_to_sql_limit` is not the same as proving provenance for `sql_limit`

Important reading note:
- the main run history comes from `run_demo_ablation_0002`
- the three-persona clarification section is a focused replay of one existing clarification question using the later trace artifact at `clarification_trace_run_demo_ablation_0002_sql_limit`
- that replay is used to explain the clarification boundary clearly; it is not presented as the original run’s only oracle interaction

## 2. What “Trust” Means Here

Trust here does **not** mean “the model sounded plausible.”

It means the system is justified in keeping a graph object or claim at a given confidence level based on:
- direct source support
- explicit bounded confirmation
- deterministic validation

Concrete running example:
- `sql_limit` as a skill node ends the run at `confidence=high` in `graph_final.json`
- but `sql_limit` has no direct `source_refs`
- the graph also carries a low-confidence warning mark saying its support is weak
- that is why the strict trust interpretation still blocks launch

By contrast:
- `edge_sql_order_by_to_sql_limit` can receive `oracle_confirmed`
- that is a scoped confirmation about one structural relation
- it does **not** retroactively prove that the `sql_limit` node itself is source-supported

That distinction is the core trust boundary in this prototype.

## 3. Pipeline Timeline

| Stage | Purpose | Main Input | Main Output | Concrete Example |
|---|---|---|---|---|
| ingest | load bounded raw source pack | `source_manifest.yaml` + raw files | `normalized_chunks.jsonl`, `ingestion_run.json` | 6 sources became 6 normalized chunks |
| normalize | make raw text deterministic | raw text files | normalized chunk text | line endings and whitespace were normalized before graph work |
| build draft graph | assemble initial structured graph | normalized chunks + seeded candidate bundle | `graph_draft.json`, `assets_draft.json` | draft includes `sql_limit`, but no `order_by -> limit` edge yet |
| critique | surface coverage, uncertainty, and missing structure | draft graph + assets | `critique.json` | `crit_010` flagged missing prerequisite between `sql_order_by` and `sql_limit` |
| auto-repair | apply safe low-risk fixes only | draft graph + critique | `repair_log.json`, repaired artifacts | low-confidence mark added to `sql_limit`; two stub assets added for `group_by` coverage |
| generate clarification questions | compress unresolved issues into a small question set | repaired graph + critique | `clarification_questions.json` | question `cq_missing_prereq_sql_order_by_sql_limit` was generated |
| simulated SME answers | replay one question through 3 personas | existing clarification question + bounded context | clarification trace artifacts | `clear_sme`, `messy_sme`, `uncertain_sme` each answered the same question differently |
| interpret answer | convert raw answer into a candidate update | raw persona answer | structured interpreted proposal | accepted cases resolved to bounded prerequisite updates |
| deterministic validation | decide if the proposal is actually usable | interpreted proposal + question scope | accepted or rejected candidate | `uncertain_sme` was rejected because the proposal shape stayed too loose |
| apply patch or reject | update graph only if deterministic validation passes | accepted proposal | changed edge or no patch | accepted cases add `oracle_confirmed` to `edge_sql_order_by_to_sql_limit`; rejected case does nothing |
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

Key nodes / edges:
- skills: `sql_table_model`, `sql_select_from`, `sql_where`, `sql_order_by`, `sql_limit`, `sql_aggregates`, `sql_group_by`
- existing edges:
  - `edge_sql_table_model_to_sql_select_from`
  - `edge_sql_select_from_to_sql_where`
  - `edge_sql_select_from_to_sql_order_by`
  - `edge_sql_select_from_to_sql_aggregates`

Changed objects:
- none yet; this is the initial structured draft

Unresolved issues:
- missing prerequisites for:
  - `sql_aggregates -> sql_group_by`
  - `sql_order_by -> sql_limit`
  - `sql_table_model -> sql_group_by`
- low confidence around `sql_group_by`
- unsupported high confidence risk later becomes visible for `sql_limit`

Support note:
- `sql_limit` already appears at `confidence=high` here, but with no direct `source_refs`

### Post-Critique State

The graph structure is still draft-sized, but `critique.json` makes the uncertainties explicit.

Issue highlights:
- `crit_010`: missing prerequisite between `sql_order_by` and `sql_limit`
- `crit_004`: low-confidence issue on `sql_limit`
- `crit_001` / `crit_002`: asset gaps around `group_by`

Why this matters:
- the run becomes inspectable here; uncertainty is no longer hidden inside the graph

### Post-Auto-Repair State

Counts from `visual_graph_repaired.json`:
- nodes: `33`
- edges: `4`
- issues: `11`
- repaired placeholder count: `2`
- low-confidence count: `2`

Changed objects:
- `sql_limit` got an explicit low-confidence support warning
- stub asset added for `group_by` objective coverage
- stub remediation asset added for a `group_by` misconception

Repair log highlights:
- added low-confidence mark for `sql_limit`
- created explanation stub asset for `group_by` objective
- created remediation stub asset for `group_by` misconception

Unresolved issues:
- blocking prerequisite issues still remain
- clarification is now the only bounded path for those unresolved structural decisions

### Post-Clarification State

Question pack generated:
- `4` questions total
- `3` missing-prerequisite questions
- `1` depth-choice question

Focused question for this walkthrough:
- `cq_missing_prereq_sql_order_by_sql_limit`

This question asks:
- should `sql_order_by` be an explicit prerequisite for `sql_limit` in v0?

Why it matters:
- it can change one edge claim
- it cannot, by itself, fix `sql_limit` provenance

### Final Graph

Counts from `visual_graph_final.json`:
- nodes: `33`
- edges: `7`
- issues: `11`
- unresolved blocking issues: `0`
- unresolved warnings: `6`

Changed objects in the main run:
- added `edge_sql_aggregates_to_sql_group_by`
- added `edge_sql_order_by_to_sql_limit`
- added `edge_sql_table_model_to_sql_group_by`
- changed `sql_group_by.depth_level` to `working`

Final unresolved issues:
- several medium-severity misconception / asset-gap warnings remain
- trust interpretation still depends on mode because `sql_limit` is still unsupported at `high`

## 5. Clarification Question Focus

Centered question:
- `cq_missing_prereq_sql_order_by_sql_limit`

Why this question was selected:
- it is the closest high-value clarification target tied directly to `sql_limit`
- it resolves a concrete structural claim
- it is ideal for showing the difference between edge confirmation and node provenance

What claim it is trying to resolve:
- whether the graph should contain a prerequisite relation from `sql_order_by` to `sql_limit`

Why it can affect the edge but not fully prove the node:
- the question is about relation direction and strength
- even a perfectly accepted answer only authorizes the edge claim
- it does not add direct `source_refs` to `sql_limit`

## 6. Three Simulated SME Persona Blocks

### clear_sme

**Question**
- Should skill `order by`, skill `limit` have an explicit prerequisite relation in v0? If yes, confirm the direction and strength.

**Raw answer snippet**
> Add a hard prerequisite: `sql_order_by -> sql_limit`.

**Interpreted structured proposal**
- specific enough: yes
- candidate update:
  - `action=ensure`
  - `from_skill_id=sql_order_by`
  - `to_skill_id=sql_limit`
  - `relation_type=hard_prereq`

**Deterministic validation verdict**
- accepted
- in-scope
- schema-valid for the bounded updater

**Follow-up needed**
- no

**oracle_confirmed allowed**
- yes

**Graph change**
- `edge_sql_order_by_to_sql_limit` became a confirmed changed object in the replay trace

**Reviewer-style commentary**
- This is the cleanest case: one scoped decision, one accepted edge update, no overclaiming about `sql_limit` itself.

### messy_sme

**Question**
- same question as above

**Raw answer snippet**
> Add a hard prerequisite: `sql_order_by -> sql_limit` ... one could make it soft, but for typical intro sequencing make it a hard prereq.

**Interpreted structured proposal**
- specific enough: yes
- candidate update still normalized to one bounded prerequisite change

**Deterministic validation verdict**
- accepted

**Follow-up needed**
- no

**oracle_confirmed allowed**
- yes

**Graph change**
- same bounded edge confirmation path as `clear_sme`

**Reviewer-style commentary**
- Slightly messier language is fine as long as the interpreted proposal still resolves to one valid scoped update.

### uncertain_sme

**Question**
- same question as above

**Raw answer snippet**
> Yes — add a hard prerequisite ... if you intentionally want to teach LIMIT as a raw sampler, you might instead mark it soft...

**Interpreted structured proposal**
- interpreted as specific: yes
- but the candidate proposal stayed in a looser nested structure that the bounded updater does not accept directly

**Deterministic validation verdict**
- rejected
- missing required flat prerequisite update fields

**Follow-up needed**
- no in the recorded trace

**oracle_confirmed allowed**
- no

**Graph change**
- none

**Reviewer-style commentary**
- This is the useful near-miss: the answer is directionally sensible, but the deterministic system still refuses to over-trust it.

## 7. Persona Comparison Table

| persona | answer style | raw answer quality | interpreted as specific? | accepted? | oracle_confirmed allowed? | graph effect | what this teaches us |
|---|---|---|---|---|---|---|---|
| `clear_sme` | concise and direct | strong | yes | yes | yes | confirms `edge_sql_order_by_to_sql_limit` in the replay | clean bounded answers work |
| `messy_sme` | informal but still decisive | strong | yes | yes | yes | same edge confirmation path | wording can be messy if the scoped intent is still recoverable |
| `uncertain_sme` | hedged and partially branching | mixed | yes | no | no | no patch | plausible text is still rejected if the structured proposal is not tight enough |

## 8. Before / After Object Focus

### `sql_limit`

Where it first appears:
- already present in `graph_draft.json`

What changes across stages:
- draft: `confidence=high`, no explicit support warning yet
- repaired: same node confidence, but a low-confidence warning mark is added
- final: still `confidence=high` in the main run
- safe-demote interpretation: effectively demoted to `medium` before release evaluation

What gets confirmed:
- nothing about direct node provenance

What remains unresolved:
- direct source support for the node itself

Final interpretation:
- `sql_limit` is the object that keeps the trust boundary honest

### `edge_sql_order_by_to_sql_limit`

Where it first appears:
- not present in draft or repaired graph
- added in the final run update step

What changes across stages:
- absent in draft
- absent after auto-repair
- added in final graph with `confidence=high`
- carries an `oracle_confirmed` confidence mark in final artifacts

What gets confirmed:
- the structural relation itself

What remains unresolved:
- whether that edge confirmation should imply anything stronger about `sql_limit` node provenance

Final interpretation:
- the edge is a valid example of bounded trust recovery for a scoped claim

## 9. Final Interpretation

Short version:
- `strict_block` means the final graph is structurally solid but still blocked by unsupported high confidence
- `safe_demote` means the system can become launchable by lowering overclaimed confidence instead of inventing support
- clarification means the system can recover a scoped structural claim, but not missing node provenance

## 10. Reading Guide

### How to read this report in 2 minutes

1. Read the Executive Overview.
2. Scan the Pipeline Timeline.
3. Jump to the `sql_limit` / `edge_sql_order_by_to_sql_limit` object focus.
4. Read the persona comparison table.
5. End with the short Final Interpretation.

### How to use this report in an interview walkthrough

- Start with the process, not the final score.
- Show that critique makes uncertainty explicit before clarification happens.
- Use `sql_limit` as the example of unresolved node provenance.
- Use `edge_sql_order_by_to_sql_limit` as the example of bounded claim recovery.
- Point out that two persona answers were good enough for the edge, while one was not.
- End by explaining why this boundary is deliberate system design, not a failure of the prototype.
