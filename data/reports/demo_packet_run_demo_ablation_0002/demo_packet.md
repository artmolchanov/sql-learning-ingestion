# Demo Packet: run_demo_ablation_0002

## Executive Summary

This prototype ingests bounded SQL teaching materials, reconstructs a structured learning graph, critiques gaps and uncertainty, applies low-risk repairs, asks a very small number of clarification questions, and exports a trust-aware final package.

The key trust issue in this demo is `sql_limit`: the final graph contains `sql_limit` at `confidence=high`, but the node has no direct `source_refs` and no qualifying confirmation mark. The no-gold trust rule therefore blocks launch in `strict_block` mode.

The three outcomes below show that the system can:
- refuse launch when unsupported high confidence remains
- become launchable when unsupported `high` is deterministically demoted
- accept bounded clarification for a specific edge claim without pretending that this recovers missing node provenance

## Scenario A: blocked_by_trust

**Purpose**
Show that structurally clean output is still blocked when unsupported high-confidence content remains.

**Key Mechanism**
`strict_block` reconciliation preserves unsupported `high` confidence as a blocker.

**Outcome**
- `bundle_valid=true`
- `launchable=false`
- blocker: `unsupported_high_confidence_additions`

**What Was Allowed**
- structural validity
- full bounded critical coverage
- previously confirmed prerequisite edges with `oracle_confirmed`

**What Was Not Allowed**
- keeping `sql_limit` at `confidence=high` without `source_refs`, `direct_source_support`, or `oracle_confirmed`

## Scenario B: launchable_after_demotion

**Purpose**
Show a bounded operational escape hatch that does not invent provenance.

**Key Mechanism**
`safe_demote` lowers unsupported `high` confidence to `medium` before release evaluation.

**Outcome**
- `bundle_valid=true`
- `launchable=true`
- `sql_limit` is demoted from `high` to `medium` in the effective evaluation graph

**What Was Allowed**
- demotion of unsupported `high`
- preservation of the no-gold trust rule
- launch once the trust blocker is removed

**What Was Not Allowed**
- fake source support
- automatic conversion of weak support into trusted provenance

## Scenario C: bounded_confirmation_for_specific_claim

**Purpose**
Show that clarification can recover a scoped claim without overclaiming broader trust recovery.

**Key Mechanism**
The system asked `cq_missing_prereq_sql_order_by_sql_limit` and ran it through three simulated-human personas. The deterministic interpreter and validator remained authoritative.

**Outcome**
- `clear_sme`: accepted
- `messy_sme`: accepted
- `uncertain_sme`: rejected
- accepted cases added `oracle_confirmed` only for `edge_sql_order_by_to_sql_limit`

**What Was Allowed**
- bounded confirmation of the prerequisite edge
- `oracle_confirmed` only after in-scope, specific, deterministically accepted update

**What Was Not Allowed**
- upgrading `sql_limit` node provenance
- treating edge confirmation as proof that the `sql_limit` skill node itself is source-supported

## Compact Comparison

| scenario | launchable? | trust status | confidence effect | provenance added? | reviewer interpretation / takeaway |
|---|---|---|---|---|---|
| `blocked_by_trust` | no | unsupported high-confidence node remains | none | no | Correctly blocked: the graph is structurally clean but still not trustworthy enough |
| `launchable_after_demotion` | yes | blocker removed by bounded demotion | `sql_limit` effective confidence lowered to `medium` | no | Operationally launchable without pretending the missing provenance exists |
| `bounded_confirmation_for_specific_claim` | mixed | scoped claim can be trusted when explicitly confirmed | `oracle_confirmed` added to `edge_sql_order_by_to_sql_limit` in accepted cases | no, node provenance still absent | Clarification is useful for edges and scoped decisions, not for fabricating node support |

## Trust Boundary

The system can recover:
- explicit prerequisite direction and strength for a targeted edge
- bounded depth or priority decisions when the answer is specific enough
- `oracle_confirmed` confidence only for the exact accepted object(s)

The system cannot recover:
- missing source provenance for a node like `sql_limit`
- broad pedagogical truth from a vague or partially structured answer
- node-level trust just because a related edge was confirmed

Confirming `edge_sql_order_by_to_sql_limit` is not the same as proving that `sql_limit` as a skill node is directly supported by the source pack. The edge answer only authorizes one scoped structural relation. The node still lacks direct support.

This is a feature, not a bug. It keeps the trust boundary legible:
- clarification can recover bounded claims
- unsupported high-confidence nodes stay visible
- launchability can improve through demotion without falsifying provenance

## Interview-Ready Takeaways

- The system separates structure, support, and human judgment instead of collapsing them into one opaque confidence score.
- A structurally valid graph is not automatically trustworthy; unsupported high-confidence nodes still block release.
- Clarification is scoped to unresolved, high-value ambiguity and cannot act as a hidden free-form editing channel.
- `oracle_confirmed` is gated by deterministic scope validation and patch acceptance, not by raw model text alone.
- `safe_demote` is an operational control, not a truth upgrade; it removes overclaiming without fabricating provenance.
- The demo shows two different recovery paths: operational recovery through demotion and scoped trust recovery for a specific claim.
- The remaining gap around `sql_limit` is honest and inspectable, which is exactly what you want in a bounded human-in-the-loop transformation system.

## Source Artifacts

- Strict run: `/Users/marty/Documents/sql-learning-ingestion-v0/data/runs/run_demo_ablation_0002_strict`
- Safe run: `/Users/marty/Documents/sql-learning-ingestion-v0/data/runs/run_demo_ablation_0002_safe`
- Clarification trace: `/Users/marty/Documents/sql-learning-ingestion-v0/data/reports/clarification_trace_run_demo_ablation_0002_sql_limit`
