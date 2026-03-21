from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.eval.matching import (
    is_sparse_gold,
    match_nodes_by_type,
    match_prerequisite_edges,
    prerequisite_direction_error_count,
)
from src.eval.metrics import aggregate_node_metrics, critical_recall, edge_metrics, mastery_evidence_coverage
from src.export.summary import (
    build_release_checklist,
    compute_stage_metrics,
    export_completeness_score,
)
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact


STAGE_FILES = {
    "draft": ("graph_draft.json", "assets_draft.json", "critique.json"),
    "repaired": ("graph_draft_repaired.json", "assets_draft_repaired.json", "critique.json"),
    "final": ("graph_final.json", "assets_final.json", "critique_final.json"),
}
RESOLVED_ISSUE_STATUSES = {"closed", "repaired", "rejected"}


def compare_run_to_gold(run_dir: str | Path, gold_dir: str | Path) -> dict[str, Any]:
    run_path = Path(run_dir)
    gold_path = Path(gold_dir)

    gold_graph = GraphArtifact.model_validate_and_schema(_read_json(gold_path / "graph_gold.json"))
    gold_assets = AssetsArtifact.model_validate_and_schema(_read_json(gold_path / "assets_gold.json"))
    weak_gold = is_sparse_gold(gold_graph, gold_assets)

    stages: dict[str, Any] = {}
    for stage, files in STAGE_FILES.items():
        graph_path, assets_path, critique_path = [run_path / name for name in files]
        if not graph_path.exists() or not assets_path.exists():
            stages[stage] = {"available": False, "reason": "missing_stage_artifacts"}
            continue
        graph = GraphArtifact.model_validate_and_schema(_read_json(graph_path))
        assets = AssetsArtifact.model_validate_and_schema(_read_json(assets_path))
        critique = (
            CritiqueArtifact.model_validate_and_schema(_read_json(critique_path))
            if critique_path.exists()
            else None
        )
        node_matches = match_nodes_by_type(graph, assets, gold_graph, gold_assets)
        edge_match = match_prerequisite_edges(graph, gold_graph)
        stage_metrics = compute_stage_metrics(graph, assets, critique)
        objective_gold_ids = _critical_objective_ids(gold_graph)
        misconception_gold_ids = _critical_misconception_ids(gold_graph)

        objective_match_stats = node_matches["objective"]
        misconception_match_stats = node_matches["misconception"]
        evidence_match_stats = node_matches["evidence"]
        stages[stage] = {
            "available": True,
            "weak_gold": weak_gold,
            "structural_metrics": stage_metrics,
            "node_metrics": aggregate_node_metrics(node_matches),
            "edge_metrics": edge_metrics(edge_match),
            "critical_objective_recall": critical_recall(
                set(objective_match_stats.matched_gold_ids), objective_gold_ids
            ),
            "critical_misconception_recall": critical_recall(
                set(misconception_match_stats.matched_gold_ids), misconception_gold_ids
            ),
            "mastery_evidence_coverage": mastery_evidence_coverage(
                set(evidence_match_stats.matched_gold_ids),
                {evidence.evidence_id for evidence in gold_graph.mastery_evidence},
            ),
            "prerequisite_direction_error_count": prerequisite_direction_error_count(graph, gold_graph),
            "export_completeness_score": (
                export_completeness_score(run_path) if stage == "final" else None
            ),
        }

    release_checklist = build_release_checklist(
        run_path,
        export_completeness_score=export_completeness_score(run_path),
        critical_objective_recall=_stage_metric(stages, "final", "critical_objective_recall"),
        critical_misconception_recall=_stage_metric(stages, "final", "critical_misconception_recall"),
    )
    ablation_recovery = _ablation_recovery_summary(stages)
    deltas = _stage_deltas(stages)

    return {
        "run_id": run_path.name,
        "gold_dir": str(gold_path),
        "weak_gold": weak_gold,
        "stages": stages,
        "deltas": deltas,
        "ablation_recovery": ablation_recovery,
        "release_checklist": release_checklist,
    }


def _critical_objective_ids(graph: GraphArtifact) -> set[str]:
    priority_ids = {
        objective.objective_id for objective in graph.learning_objectives if objective.priority == "high"
    }
    return priority_ids or {objective.objective_id for objective in graph.learning_objectives}


def _critical_misconception_ids(graph: GraphArtifact) -> set[str]:
    priority_ids = {
        misconception.misconception_id
        for misconception in graph.misconceptions
        if misconception.severity in {"high", "medium"}
    }
    return priority_ids or {misconception.misconception_id for misconception in graph.misconceptions}


def _stage_metric(stages: dict[str, Any], stage: str, key: str) -> float | None:
    payload = stages.get(stage, {})
    if not payload.get("available"):
        return None
    return payload.get(key)


def _ablation_recovery_summary(stages: dict[str, Any]) -> dict[str, Any]:
    repaired = stages.get("repaired", {})
    final = stages.get("final", {})

    repaired_blockers = _nested_metric(repaired, "structural_metrics", "unresolved_blocking_issues")
    final_blockers = _nested_metric(final, "structural_metrics", "unresolved_blocking_issues")
    draft_nodes = _nested_metric(stages.get("draft", {}), "node_metrics", "overall", "f1")
    final_nodes = _nested_metric(final, "node_metrics", "overall", "f1")
    draft_edges = _nested_metric(stages.get("draft", {}), "edge_metrics", "f1")
    final_edges = _nested_metric(final, "edge_metrics", "f1")
    draft_node_matches = _nested_metric(stages.get("draft", {}), "node_metrics", "overall", "matched_count")
    final_node_matches = _nested_metric(final, "node_metrics", "overall", "matched_count")
    draft_edge_matches = _nested_metric(stages.get("draft", {}), "edge_metrics", "matched_count")
    final_edge_matches = _nested_metric(final, "edge_metrics", "matched_count")
    final_release = final.get("release_checklist") or {}

    improvement_detected = any(
        value
        for value in [
            _improved(draft_nodes, final_nodes),
            _improved(draft_edges, final_edges),
            _improved_count(draft_node_matches, final_node_matches),
            _improved_count(draft_edge_matches, final_edge_matches),
            repaired_blockers is not None and final_blockers is not None and final_blockers < repaired_blockers,
        ]
    )
    structural_regression = any(
        value
        for value in [
            final_release.get("referential_integrity_valid") is False,
            final_release.get("no_illegal_cycles") is False,
        ]
    )
    return {
        "gaps_detected": {"draft_blockers": _nested_metric(stages.get("draft", {}), "structural_metrics", "unresolved_blocking_issues")},
        "auto_recovered": {"repaired_blockers": repaired_blockers},
        "required_oracle": {"final_blockers": final_blockers},
        "still_unresolved": {"final_unresolved_blockers": final_blockers},
        "improvement_detected": improvement_detected,
        "material_improvement": improvement_detected and not structural_regression,
    }


def _stage_deltas(stages: dict[str, Any]) -> dict[str, Any]:
    return {
        "draft_to_repaired": _delta_payload(stages.get("draft", {}), stages.get("repaired", {})),
        "repaired_to_final": _delta_payload(stages.get("repaired", {}), stages.get("final", {})),
        "draft_to_final": _delta_payload(stages.get("draft", {}), stages.get("final", {})),
    }


def _delta_payload(from_stage: dict[str, Any], to_stage: dict[str, Any]) -> dict[str, Any]:
    if not from_stage.get("available") or not to_stage.get("available"):
        return {"available": False}
    return {
        "available": True,
        "node_f1_delta": _subtract(
            _nested_metric(to_stage, "node_metrics", "overall", "f1"),
            _nested_metric(from_stage, "node_metrics", "overall", "f1"),
        ),
        "edge_f1_delta": _subtract(
            _nested_metric(to_stage, "edge_metrics", "f1"),
            _nested_metric(from_stage, "edge_metrics", "f1"),
        ),
        "blocking_issue_delta": _subtract(
            _nested_metric(to_stage, "structural_metrics", "unresolved_blocking_issues"),
            _nested_metric(from_stage, "structural_metrics", "unresolved_blocking_issues"),
        ),
    }


def _nested_metric(payload: dict[str, Any], *keys: str) -> Any:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _subtract(current: float | int | None, previous: float | int | None) -> float | int | None:
    if current is None or previous is None:
        return None
    return current - previous


def _improved(previous: float | None, current: float | None) -> bool:
    if previous is None or current is None:
        return False
    return current > previous


def _improved_count(previous: int | None, current: int | None) -> bool:
    if previous is None or current is None:
        return False
    return current > previous


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
