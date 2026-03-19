from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from src.models.assets import AssetsArtifact, LearningAsset
from src.models.graph import GraphArtifact, GraphConfidence, LearningObjective, MasteryEvidence


TEACHING_ASSET_TYPES = {
    "explanation",
    "worked_example",
    "exercise",
    "hint_ladder",
    "check_for_understanding",
    "glossary_note",
}
REMEDIATION_ASSET_TYPE = "remediation_snippet"


@dataclass(frozen=True, slots=True)
class IntegrityIssue:
    code: str
    message: str
    object_id: str | None = None


def find_duplicate_ids(graph: GraphArtifact, assets: AssetsArtifact) -> list[IntegrityIssue]:
    ids = (
        [item.skill_id for item in graph.skill_nodes]
        + [item.edge_id for item in graph.prerequisite_edges]
        + [item.objective_id for item in graph.learning_objectives]
        + [item.misconception_id for item in graph.misconceptions]
        + [item.evidence_id for item in graph.mastery_evidence]
        + [item.asset_id for item in assets.assets]
    )
    duplicates = [item_id for item_id, count in Counter(ids).items() if count > 1]
    return [
        IntegrityIssue(code="duplicate_id", message=f"Duplicate ID detected: {item_id}", object_id=item_id)
        for item_id in sorted(duplicates)
    ]


def check_referential_integrity(graph: GraphArtifact, assets: AssetsArtifact) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    skill_ids = {item.skill_id for item in graph.skill_nodes}
    objective_ids = {item.objective_id for item in graph.learning_objectives}
    misconception_ids = {item.misconception_id for item in graph.misconceptions}
    evidence_ids = {item.evidence_id for item in graph.mastery_evidence}
    asset_ids = {item.asset_id for item in assets.assets}
    known_object_ids = skill_ids | objective_ids | misconception_ids | evidence_ids | asset_ids
    edge_ids = {item.edge_id for item in graph.prerequisite_edges}
    confidence_targets = known_object_ids | edge_ids

    for edge in graph.prerequisite_edges:
        if edge.from_skill_id not in skill_ids:
            issues.append(
                IntegrityIssue(
                    code="missing_skill_ref",
                    message=f"Prerequisite edge {edge.edge_id} references missing skill {edge.from_skill_id}",
                    object_id=edge.edge_id,
                )
            )
        if edge.to_skill_id not in skill_ids:
            issues.append(
                IntegrityIssue(
                    code="missing_skill_ref",
                    message=f"Prerequisite edge {edge.edge_id} references missing skill {edge.to_skill_id}",
                    object_id=edge.edge_id,
                )
            )

    for objective in graph.learning_objectives:
        if objective.skill_id not in skill_ids:
            issues.append(_missing_ref("missing_skill_ref", objective.objective_id, objective.skill_id))
        for evidence_id in objective.evidence_ids:
            if evidence_id not in evidence_ids:
                issues.append(_missing_ref("missing_evidence_ref", objective.objective_id, evidence_id))

    for evidence in graph.mastery_evidence:
        issues.extend(_check_evidence_refs(evidence, skill_ids, objective_ids))

    for misconception in graph.misconceptions:
        if misconception.skill_id not in skill_ids:
            issues.append(
                _missing_ref("missing_skill_ref", misconception.misconception_id, misconception.skill_id)
            )

    for skill in graph.skill_nodes:
        issues.extend(_check_skill_refs(skill.skill_id, "objective", skill.objective_ids, objective_ids))
        issues.extend(_check_skill_refs(skill.skill_id, "asset", skill.asset_ids, asset_ids))
        issues.extend(
            _check_skill_refs(skill.skill_id, "misconception", skill.misconception_ids, misconception_ids)
        )

    for asset in assets.assets:
        issues.extend(_check_asset_refs(asset, skill_ids, objective_ids, misconception_ids))

    for mark in graph.confidence_marks:
        issues.extend(_check_confidence_mark_refs(mark, confidence_targets))

    return issues


def detect_prerequisite_cycles(graph: GraphArtifact) -> list[IntegrityIssue]:
    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in graph.prerequisite_edges:
        adjacency[edge.from_skill_id].append(edge.to_skill_id)

    visited: set[str] = set()
    active: set[str] = set()
    path: list[str] = []
    issues: list[IntegrityIssue] = []
    seen_cycles: set[tuple[str, ...]] = set()

    def visit(node: str) -> None:
        visited.add(node)
        active.add(node)
        path.append(node)
        for neighbor in adjacency.get(node, []):
            if neighbor not in visited:
                visit(neighbor)
                continue
            if neighbor not in active:
                continue
            cycle_path = path[path.index(neighbor) :] + [neighbor]
            signature = tuple(cycle_path)
            if signature in seen_cycles:
                continue
            seen_cycles.add(signature)
            issues.append(
                IntegrityIssue(
                    code="prerequisite_cycle",
                    message=f"Prerequisite cycle detected: {' -> '.join(cycle_path)}",
                    object_id=neighbor,
                )
            )
        path.pop()
        active.remove(node)

    for skill in sorted({item.skill_id for item in graph.skill_nodes}):
        if skill not in visited:
            visit(skill)
    return issues


def check_coverage(
    graph: GraphArtifact, assets: AssetsArtifact, core_skill_ids: set[str] | None = None
) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    asset_by_objective = _map_assets_by_objective(assets.assets)
    teaching_assets_by_skill = _map_teaching_assets_by_skill(assets.assets)
    remediation_assets_by_misconception = _map_remediation_assets_by_misconception(assets.assets)

    for objective in graph.learning_objectives:
        if not objective.evidence_ids:
            issues.append(
                IntegrityIssue(
                    code="objective_missing_evidence",
                    message=f"Objective {objective.objective_id} must reference at least one evidence item",
                    object_id=objective.objective_id,
                )
            )
        if objective.objective_id not in asset_by_objective:
            issues.append(
                IntegrityIssue(
                    code="objective_missing_asset",
                    message=f"Objective {objective.objective_id} has no teaching asset coverage",
                    object_id=objective.objective_id,
                )
            )

    for misconception in graph.misconceptions:
        if misconception.severity == "high" and misconception.misconception_id not in remediation_assets_by_misconception:
            issues.append(
                IntegrityIssue(
                    code="high_severity_misconception_missing_remediation",
                    message=(
                        f"High-severity misconception {misconception.misconception_id} "
                        "has no remediation asset"
                    ),
                    object_id=misconception.misconception_id,
                )
            )

    required_skills = core_skill_ids or set()
    for skill_id in sorted(required_skills):
        if skill_id not in teaching_assets_by_skill:
            issues.append(
                IntegrityIssue(
                    code="core_skill_missing_teaching_asset",
                    message=f"Core skill {skill_id} has no teaching asset",
                    object_id=skill_id,
                )
            )

    return issues


def validate_graph_artifacts(
    graph: GraphArtifact, assets: AssetsArtifact, core_skill_ids: set[str] | None = None
) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    issues.extend(find_duplicate_ids(graph, assets))
    issues.extend(check_referential_integrity(graph, assets))
    issues.extend(detect_prerequisite_cycles(graph))
    issues.extend(check_coverage(graph, assets, core_skill_ids=core_skill_ids))
    return issues


def _missing_ref(code: str, owner_id: str, target_id: str) -> IntegrityIssue:
    return IntegrityIssue(code=code, message=f"{owner_id} references missing object {target_id}", object_id=owner_id)


def _check_skill_refs(
    skill_id: str, ref_kind: str, refs: list[str] | None, known_ids: set[str]
) -> list[IntegrityIssue]:
    if not refs:
        return []
    return [
        IntegrityIssue(
            code=f"missing_{ref_kind}_ref",
            message=f"Skill {skill_id} references missing {ref_kind} {ref_id}",
            object_id=skill_id,
        )
        for ref_id in refs
        if ref_id not in known_ids
    ]


def _check_evidence_refs(
    evidence: MasteryEvidence, skill_ids: set[str], objective_ids: set[str]
) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    if evidence.skill_id not in skill_ids:
        issues.append(_missing_ref("missing_skill_ref", evidence.evidence_id, evidence.skill_id))
    for objective_id in evidence.objective_ids or []:
        if objective_id not in objective_ids:
            issues.append(_missing_ref("missing_objective_ref", evidence.evidence_id, objective_id))
    return issues


def _check_asset_refs(
    asset: LearningAsset, skill_ids: set[str], objective_ids: set[str], misconception_ids: set[str]
) -> list[IntegrityIssue]:
    issues: list[IntegrityIssue] = []
    for skill_id in asset.skill_ids:
        if skill_id not in skill_ids:
            issues.append(_missing_ref("missing_skill_ref", asset.asset_id, skill_id))
    for objective_id in asset.objective_ids:
        if objective_id not in objective_ids:
            issues.append(_missing_ref("missing_objective_ref", asset.asset_id, objective_id))
    for misconception_id in asset.misconception_ids or []:
        if misconception_id not in misconception_ids:
            issues.append(_missing_ref("missing_misconception_ref", asset.asset_id, misconception_id))
    return issues


def _check_confidence_mark_refs(
    mark: GraphConfidence, confidence_targets: set[str]
) -> list[IntegrityIssue]:
    if mark.object_id in confidence_targets:
        return []
    return [
        IntegrityIssue(
            code="missing_confidence_target",
            message=f"Confidence mark references missing object {mark.object_id}",
            object_id=mark.object_id,
        )
    ]


def _map_assets_by_objective(assets: list[LearningAsset]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = defaultdict(list)
    for asset in assets:
        if asset.asset_type not in TEACHING_ASSET_TYPES:
            continue
        for objective_id in asset.objective_ids:
            mapping[objective_id].append(asset.asset_id)
    return mapping


def _map_teaching_assets_by_skill(assets: list[LearningAsset]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = defaultdict(list)
    for asset in assets:
        if asset.asset_type not in TEACHING_ASSET_TYPES:
            continue
        for skill_id in asset.skill_ids:
            mapping[skill_id].append(asset.asset_id)
    return mapping


def _map_remediation_assets_by_misconception(assets: list[LearningAsset]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = defaultdict(list)
    for asset in assets:
        if asset.asset_type != REMEDIATION_ASSET_TYPE:
            continue
        for misconception_id in asset.misconception_ids or []:
            mapping[misconception_id].append(asset.asset_id)
    return mapping
