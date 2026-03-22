from __future__ import annotations

import json
from pathlib import Path

from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact


SUPPORTED_REASON_CODES = {"direct_source_support", "oracle_confirmed"}
RERUN_STABILITY_FILES = (
    "graph_final.json",
    "assets_final.json",
    "critique_final.json",
    "clarification_questions.json",
)


def evaluate_unsupported_high_confidence_additions(
    graph: GraphArtifact | None,
    assets: AssetsArtifact | None,
) -> dict:
    if graph is None:
        return _metric(
            None,
            "unavailable",
            notes="Final graph is unavailable, so unsupported high-confidence additions cannot be measured.",
            numerator=0,
            denominator=0,
            unsupported_ids=[],
            supported_ids=[],
        )

    confidence_support = _supported_object_ids(graph)
    candidates: list[tuple[str, str]] = []
    unsupported: list[dict] = []
    supported: list[str] = []

    for skill in graph.skill_nodes:
        if skill.confidence == "high":
            candidates.append(("skill", skill.skill_id))
            if skill.source_refs or skill.skill_id in confidence_support:
                supported.append(skill.skill_id)
            else:
                unsupported.append({"object_type": "skill", "object_id": skill.skill_id})
    for edge in graph.prerequisite_edges:
        if edge.confidence == "high":
            candidates.append(("prerequisite_edge", edge.edge_id))
            if edge.source_refs or edge.edge_id in confidence_support:
                supported.append(edge.edge_id)
            else:
                unsupported.append({"object_type": "prerequisite_edge", "object_id": edge.edge_id})
    for misconception in graph.misconceptions:
        if misconception.confidence == "high":
            candidates.append(("misconception", misconception.misconception_id))
            if misconception.misconception_id in confidence_support:
                supported.append(misconception.misconception_id)
            else:
                unsupported.append({"object_type": "misconception", "object_id": misconception.misconception_id})

    numerator = len(unsupported)
    denominator = len(candidates)
    value = (numerator / denominator) if denominator else 0.0
    return _metric(
        value,
        "measured",
        numerator=numerator,
        denominator=denominator,
        unsupported_ids=unsupported,
        supported_ids=sorted(supported),
        notes="Counts high-confidence graph objects and prerequisite edges without direct source refs or qualifying confidence support.",
    )


def evaluate_rerun_stability(run_dir: str | Path, compare_run_dir: str | Path | None) -> dict:
    if compare_run_dir is None:
        return _metric(
            None,
            "unavailable",
            notes="No comparison run directory was provided for rerun stability.",
            compared_files=[],
            exact_match_count=0,
            compared_file_count=0,
        )

    run_path = Path(run_dir)
    compare_path = Path(compare_run_dir)
    compared_files: list[str] = []
    exact_match_count = 0

    for file_name in RERUN_STABILITY_FILES:
        left = run_path / file_name
        right = compare_path / file_name
        if not left.exists() or not right.exists():
            continue
        compared_files.append(file_name)
        if json.loads(left.read_text(encoding="utf-8")) == json.loads(right.read_text(encoding="utf-8")):
            exact_match_count += 1

    compared_count = len(compared_files)
    value = (exact_match_count / compared_count) if compared_count else None
    return _metric(
        value,
        "measured" if compared_count else "unavailable",
        notes=None if compared_count else "No comparable rerun artifacts were found.",
        compared_files=compared_files,
        exact_match_count=exact_match_count,
        compared_file_count=compared_count,
    )


def _supported_object_ids(graph: GraphArtifact) -> set[str]:
    return {
        mark.object_id
        for mark in graph.confidence_marks
        if any(reason_code in SUPPORTED_REASON_CODES for reason_code in mark.reason_codes)
    }


def _metric(value, status: str, **extra) -> dict:
    return {"value": value, "status": status, **extra}
