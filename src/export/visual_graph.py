from __future__ import annotations

from collections import defaultdict
from typing import Any

from src.graph.integrity import check_coverage
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from src.export.summary import compute_stage_metrics


STATUS_COLOR = {
    "grounded": "#2E8B57",
    "resolved": "#2E8B57",
    "warning": "#D98E04",
    "partial": "#D98E04",
    "blocker": "#C0392B",
    "unresolved": "#C0392B",
    "placeholder": "#7F8C8D",
    "low_confidence": "#5B6C8F",
}
RESOLVED_ISSUE_STATUSES = {"closed", "repaired", "rejected"}


def build_visual_graph_payload(
    *,
    stage: str,
    generated_from: list[str],
    graph: GraphArtifact,
    assets: AssetsArtifact,
    critique: CritiqueArtifact | None = None,
    launch_blockers: list[str] | None = None,
) -> dict[str, Any]:
    coverage_issues = check_coverage(graph, assets)
    metrics = compute_stage_metrics(graph, assets, critique)
    if stage == "final":
        metrics["launch_blockers"] = launch_blockers or []
    else:
        metrics["launch_blockers"] = None

    unresolved_issues_by_object = _map_unresolved_issues(critique)
    objective_ids_by_skill = defaultdict(list)
    evidence_ids_by_skill = defaultdict(list)
    misconception_ids_by_skill = defaultdict(list)
    asset_ids_by_skill = defaultdict(list)
    repaired_asset_ids_by_skill = defaultdict(list)

    for objective in graph.learning_objectives:
        objective_ids_by_skill[objective.skill_id].append(objective.objective_id)
    for evidence in graph.mastery_evidence:
        evidence_ids_by_skill[evidence.skill_id].append(evidence.evidence_id)
    for misconception in graph.misconceptions:
        misconception_ids_by_skill[misconception.skill_id].append(misconception.misconception_id)
    for asset in assets.assets:
        for skill_id in asset.skill_ids:
            asset_ids_by_skill[skill_id].append(asset.asset_id)
            if asset.source_origin == "repaired":
                repaired_asset_ids_by_skill[skill_id].append(asset.asset_id)

    low_confidence_ids = {mark.object_id for mark in graph.confidence_marks if mark.confidence == "low"}
    coverage_codes_by_object = defaultdict(list)
    for issue in coverage_issues:
        if issue.object_id is not None:
            coverage_codes_by_object[issue.object_id].append(issue.code)

    nodes: list[dict[str, Any]] = []
    for skill in sorted(graph.skill_nodes, key=lambda item: item.skill_id):
        linked_issue_ids = sorted(unresolved_issues_by_object.get(skill.skill_id, []))
        objective_ids = sorted(objective_ids_by_skill.get(skill.skill_id, []))
        misconception_ids = sorted(misconception_ids_by_skill.get(skill.skill_id, []))
        status_class = _skill_status_class(
            skill.skill_id,
            linked_issue_ids,
            low_confidence_ids,
            repaired_asset_ids_by_skill,
        )
        markers = _skill_markers(
            skill.skill_id,
            low_confidence_ids,
            repaired_asset_ids_by_skill,
            coverage_codes_by_object,
        )
        nodes.append(
            {
                "id": skill.skill_id,
                "label": skill.name,
                "node_type": "skill",
                "status_class": status_class,
                "color": STATUS_COLOR[status_class],
                "confidence": skill.confidence,
                "markers": markers,
                "details": {
                    "description": skill.description,
                    "objective_ids": objective_ids,
                    "misconception_ids": misconception_ids,
                    "evidence_ids": sorted(evidence_ids_by_skill.get(skill.skill_id, [])),
                    "asset_ids": sorted(asset_ids_by_skill.get(skill.skill_id, [])),
                    "placeholder_asset_ids": sorted(repaired_asset_ids_by_skill.get(skill.skill_id, [])),
                    "unresolved_issue_ids": linked_issue_ids,
                    "coverage_issue_codes": sorted(
                        set(
                            coverage_codes_by_object.get(skill.skill_id, [])
                            + [coverage_codes_by_object.get(objective_id, [None])[0] for objective_id in objective_ids]
                        )
                        - {None}
                    ),
                },
            }
        )

    edges: list[dict[str, Any]] = []
    for edge in sorted(graph.prerequisite_edges, key=lambda item: item.edge_id):
        status_class = "low_confidence" if edge.edge_id in low_confidence_ids else "grounded"
        linked_issue_ids = sorted(unresolved_issues_by_object.get(edge.edge_id, []))
        if linked_issue_ids:
            status_class = "warning"
        edges.append(
            {
                "id": edge.edge_id,
                "source": edge.from_skill_id,
                "target": edge.to_skill_id,
                "edge_type": edge.relation_type,
                "status_class": status_class,
                "color": STATUS_COLOR[status_class],
                "markers": (["low_confidence"] if edge.edge_id in low_confidence_ids else []) + linked_issue_ids,
            }
        )

    return {
        "stage": stage,
        "generated_from": generated_from,
        "metrics": metrics,
        "nodes": nodes,
        "edges": edges,
    }


def _map_unresolved_issues(critique: CritiqueArtifact | None) -> dict[str, list[str]]:
    issue_map: dict[str, list[str]] = defaultdict(list)
    if critique is None:
        return issue_map
    for issue in critique.issues:
        if issue.status in RESOLVED_ISSUE_STATUSES:
            continue
        for object_id in issue.target_object_ids:
            issue_map[object_id].append(issue.issue_id)
    return issue_map


def _skill_status_class(
    skill_id: str,
    linked_issue_ids: list[str],
    low_confidence_ids: set[str],
    repaired_asset_ids_by_skill: dict[str, list[str]],
) -> str:
    if linked_issue_ids:
        return "warning"
    if skill_id in low_confidence_ids:
        return "low_confidence"
    if repaired_asset_ids_by_skill.get(skill_id):
        return "placeholder"
    return "grounded"


def _skill_markers(
    skill_id: str,
    low_confidence_ids: set[str],
    repaired_asset_ids_by_skill: dict[str, list[str]],
    coverage_codes_by_object: dict[str, list[str]],
) -> list[str]:
    markers: list[str] = []
    if skill_id in low_confidence_ids:
        markers.append("low_confidence")
    if repaired_asset_ids_by_skill.get(skill_id):
        markers.append("placeholder_assets")
    markers.extend(sorted(set(coverage_codes_by_object.get(skill_id, []))))
    return markers
