from __future__ import annotations

from src.critique.issue_builder import DeterministicFinding, build_critique_artifact
from src.graph.ids import normalize_id_fragment
from src.graph.integrity import IntegrityIssue, validate_graph_artifacts
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact


OUT_OF_SCOPE_TERMS = {
    "join",
    "joins",
    "subquery",
    "subqueries",
    "window",
    "windows",
    "ddl",
    "dml",
    "insert",
    "update",
    "delete",
    "having",
}

HIGH_CONFIDENCE_WITHOUT_SUPPORT_CODES = {"weak_source_support", "missing_example_support"}

MISSING_PREREQ_RULES = (
    ("group_by", "aggregates", "GROUP BY should build on aggregate reasoning in v0."),
    ("group_by", "table_model", "GROUP BY should depend on the table/row/column mental model in v0."),
    ("limit", "order_by", "LIMIT examples in v0 should pair with ORDER BY to avoid unstable result ordering."),
)


def critique_graph_artifacts(
    run_id: str, graph: GraphArtifact, assets: AssetsArtifact, core_skill_ids: set[str] | None = None
) -> CritiqueArtifact:
    findings = collect_deterministic_findings(graph, assets, core_skill_ids=core_skill_ids)
    return build_critique_artifact(run_id=run_id, findings=findings)


def collect_deterministic_findings(
    graph: GraphArtifact, assets: AssetsArtifact, core_skill_ids: set[str] | None = None
) -> list[DeterministicFinding]:
    findings: list[DeterministicFinding] = []
    findings.extend(_find_out_of_scope_nodes(graph))
    findings.extend(_find_missing_skill_objectives(graph))
    findings.extend(_find_missing_skill_evidence(graph))
    findings.extend(_find_missing_skill_misconceptions(graph))
    findings.extend(_find_missing_prereq_candidates(graph))
    findings.extend(_find_low_confidence_hotspots(graph))
    findings.extend(_map_integrity_issues(validate_graph_artifacts(graph, assets, core_skill_ids=core_skill_ids)))
    return findings


def _find_out_of_scope_nodes(graph: GraphArtifact) -> list[DeterministicFinding]:
    findings: list[DeterministicFinding] = []
    for skill in graph.skill_nodes:
        searchable_text = f"{skill.skill_id} {skill.name} {skill.description}".lower()
        matches = sorted(term for term in OUT_OF_SCOPE_TERMS if term in searchable_text)
        if not matches:
            continue
        findings.append(
            DeterministicFinding(
                issue_type="out_of_scope",
                severity="high",
                description=f"Skill {skill.skill_id} includes out-of-scope SQL concept(s): {', '.join(matches)}.",
                target_object_ids=(skill.skill_id,),
                proposed_action="manual_review",
                auto_repairable=False,
                evidence=tuple(matches),
            )
        )
    return findings


def _find_missing_skill_objectives(graph: GraphArtifact) -> list[DeterministicFinding]:
    objective_ids_by_skill = {skill.skill_id: [] for skill in graph.skill_nodes}
    for objective in graph.learning_objectives:
        objective_ids_by_skill.setdefault(objective.skill_id, []).append(objective.objective_id)

    return [
        DeterministicFinding(
            issue_type="missing_objective",
            severity="high",
            description=f"Skill {skill_id} has no linked learning objectives.",
            target_object_ids=(skill_id,),
            proposed_action="ask_oracle",
            auto_repairable=False,
        )
        for skill_id, objective_ids in sorted(objective_ids_by_skill.items())
        if not objective_ids
    ]


def _find_missing_skill_evidence(graph: GraphArtifact) -> list[DeterministicFinding]:
    evidence_by_skill = {skill.skill_id: set() for skill in graph.skill_nodes}
    for evidence in graph.mastery_evidence:
        evidence_by_skill.setdefault(evidence.skill_id, set()).add(evidence.evidence_id)
    for objective in graph.learning_objectives:
        evidence_by_skill.setdefault(objective.skill_id, set()).update(objective.evidence_ids)

    return [
        DeterministicFinding(
            issue_type="missing_evidence",
            severity="high",
            description=f"Skill {skill_id} has no mastery evidence coverage.",
            target_object_ids=(skill_id,),
            proposed_action="ask_oracle",
            auto_repairable=False,
        )
        for skill_id, evidence_ids in sorted(evidence_by_skill.items())
        if not evidence_ids
    ]


def _find_missing_skill_misconceptions(graph: GraphArtifact) -> list[DeterministicFinding]:
    misconception_ids_by_skill = {skill.skill_id: set() for skill in graph.skill_nodes}
    for misconception in graph.misconceptions:
        misconception_ids_by_skill.setdefault(misconception.skill_id, set()).add(misconception.misconception_id)

    return [
        DeterministicFinding(
            issue_type="missing_misconception",
            severity="medium",
            description=f"Skill {skill_id} has no misconception coverage.",
            target_object_ids=(skill_id,),
            proposed_action="ask_oracle",
            auto_repairable=False,
        )
        for skill_id, misconception_ids in sorted(misconception_ids_by_skill.items())
        if not misconception_ids
    ]


def _find_missing_prereq_candidates(graph: GraphArtifact) -> list[DeterministicFinding]:
    findings: list[DeterministicFinding] = []
    skill_ids_by_fragment: dict[str, list[str]] = {}
    normalized_skill_text: dict[str, str] = {}
    for skill in graph.skill_nodes:
        normalized_text = normalize_id_fragment(f"{skill.skill_id} {skill.name}")
        normalized_skill_text[skill.skill_id] = normalized_text
        for fragment in ("group_by", "aggregates", "table_model", "order_by", "limit"):
            if fragment in normalized_text:
                skill_ids_by_fragment.setdefault(fragment, []).append(skill.skill_id)

    edge_pairs = {(edge.from_skill_id, edge.to_skill_id) for edge in graph.prerequisite_edges}
    for target_fragment, prereq_fragment, rationale in MISSING_PREREQ_RULES:
        for target_skill_id in sorted(skill_ids_by_fragment.get(target_fragment, [])):
            for prereq_skill_id in sorted(skill_ids_by_fragment.get(prereq_fragment, [])):
                if prereq_skill_id == target_skill_id:
                    continue
                if (prereq_skill_id, target_skill_id) in edge_pairs:
                    continue
                if (target_skill_id, prereq_skill_id) in edge_pairs:
                    findings.append(
                        DeterministicFinding(
                            issue_type="wrong_prereq_direction",
                            severity="high",
                            description=(
                                f"Prerequisite direction between {prereq_skill_id} and {target_skill_id} "
                                f"appears reversed. {rationale}"
                            ),
                            target_object_ids=(prereq_skill_id, target_skill_id),
                            proposed_action="ask_oracle",
                            auto_repairable=False,
                        )
                    )
                    continue
                findings.append(
                    DeterministicFinding(
                        issue_type="missing_prereq",
                        severity="high",
                        description=(
                            f"Skill {target_skill_id} may require prerequisite {prereq_skill_id}. {rationale}"
                        ),
                        target_object_ids=(prereq_skill_id, target_skill_id),
                        proposed_action="ask_oracle",
                        auto_repairable=False,
                    )
                )
    return findings


def _find_low_confidence_hotspots(graph: GraphArtifact) -> list[DeterministicFinding]:
    findings: list[DeterministicFinding] = []
    for skill in graph.skill_nodes:
        if skill.confidence == "high" and not skill.source_refs:
            findings.append(
                DeterministicFinding(
                    issue_type="low_confidence",
                    severity="medium",
                    description=f"Skill {skill.skill_id} is high confidence without explicit source support.",
                    target_object_ids=(skill.skill_id,),
                    proposed_action="auto_repair",
                    auto_repairable=True,
                    evidence=("missing_source_refs",),
                )
            )
    for edge in graph.prerequisite_edges:
        if edge.confidence == "high" and not edge.source_refs:
            findings.append(
                DeterministicFinding(
                    issue_type="low_confidence",
                    severity="medium",
                    description=f"Edge {edge.edge_id} is high confidence without explicit source support.",
                    target_object_ids=(edge.edge_id,),
                    proposed_action="auto_repair",
                    auto_repairable=True,
                    evidence=("missing_source_refs",),
                )
            )
    for mark in graph.confidence_marks:
        if mark.confidence == "low":
            findings.append(
                DeterministicFinding(
                    issue_type="low_confidence",
                    severity="medium",
                    description=f"Object {mark.object_id} is already marked low confidence.",
                    target_object_ids=(mark.object_id,),
                    proposed_action="manual_review",
                    auto_repairable=False,
                    evidence=tuple(mark.reason_codes),
                )
            )
    return findings


def _map_integrity_issues(integrity_issues: list[IntegrityIssue]) -> list[DeterministicFinding]:
    findings: list[DeterministicFinding] = []
    for issue in integrity_issues:
        findings.append(_map_integrity_issue(issue))
    return findings


def _map_integrity_issue(issue: IntegrityIssue) -> DeterministicFinding:
    if issue.code in {"objective_missing_asset", "high_severity_misconception_missing_remediation"}:
        return DeterministicFinding(
            issue_type="asset_gap",
            severity="medium",
            description=issue.message,
            target_object_ids=((issue.object_id,) if issue.object_id else tuple())[0:1],
            proposed_action="auto_repair",
            auto_repairable=True,
            evidence=(issue.code,),
        )
    if issue.code == "core_skill_missing_teaching_asset":
        return DeterministicFinding(
            issue_type="asset_gap",
            severity="medium",
            description=issue.message,
            target_object_ids=((issue.object_id,) if issue.object_id else tuple())[0:1],
            proposed_action="auto_repair",
            auto_repairable=True,
            evidence=(issue.code,),
        )
    auto_repairable = issue.code in {"missing_objective_ref", "missing_asset_ref", "missing_misconception_ref"}
    proposed_action = "auto_repair" if auto_repairable else "manual_review"
    return DeterministicFinding(
        issue_type="graph_integrity",
        severity="high",
        description=issue.message,
        target_object_ids=((issue.object_id,) if issue.object_id else tuple())[0:1],
        proposed_action=proposed_action,
        auto_repairable=auto_repairable,
        evidence=(issue.code,),
    )
