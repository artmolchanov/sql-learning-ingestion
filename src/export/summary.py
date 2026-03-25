from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.critique.deterministic import OUT_OF_SCOPE_TERMS
from src.graph.integrity import validate_graph_artifacts
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact, LearnerGoalProfile
from src.models.trace import TraceArtifact


FINAL_REQUIRED_FILES = [
    "graph_final.json",
    "assets_final.json",
    "critique_final.json",
    "trace.json",
]
EXPORT_REQUIRED_FILES = FINAL_REQUIRED_FILES + [
    "profiles.json",
    "export_summary.json",
    "export_bundle.json",
]
RESOLVED_ISSUE_STATUSES = {"closed", "repaired", "rejected"}


def load_final_artifacts(run_dir: str | Path) -> tuple[GraphArtifact, AssetsArtifact, CritiqueArtifact, TraceArtifact]:
    run_path = Path(run_dir)
    graph = GraphArtifact.model_validate_and_schema(_read_json(run_path / "graph_final.json"))
    assets = AssetsArtifact.model_validate_and_schema(_read_json(run_path / "assets_final.json"))
    critique = CritiqueArtifact.model_validate_and_schema(_read_json(run_path / "critique_final.json"))
    trace = TraceArtifact.model_validate_and_schema(_read_json(run_path / "trace.json"))
    return graph, assets, critique, trace


def build_profiles_payload(graph: GraphArtifact) -> dict[str, Any]:
    all_skill_ids = sorted(skill.skill_id for skill in graph.skill_nodes)
    intro_skill_ids = sorted(skill.skill_id for skill in graph.skill_nodes if skill.depth_level == "intro")
    high_depth_skill_ids = sorted(
        skill.skill_id for skill in graph.skill_nodes if skill.depth_level == "reinforcement"
    )
    priority_misconceptions = sorted(
        misconception.misconception_id
        for misconception in graph.misconceptions
        if misconception.severity == "high"
    )

    profiles = [
        LearnerGoalProfile.model_validate(
            {
                "profile_id": "lp_beginner",
                "name": "beginner",
                "goal_statement": graph.final_goal,
                "assumed_known_skills": [],
                "target_skills": all_skill_ids,
                "priority_misconceptions": priority_misconceptions,
                "notes": (
                    "Deterministic derived export artifact for downstream compatibility; "
                    "not a separately authored pedagogical source of truth."
                ),
            }
        ),
        LearnerGoalProfile.model_validate(
            {
                "profile_id": "lp_partial_familiarity",
                "name": "partial_familiarity",
                "goal_statement": graph.final_goal,
                "assumed_known_skills": intro_skill_ids,
                "target_skills": all_skill_ids,
                "priority_misconceptions": priority_misconceptions,
                "notes": (
                    "Deterministic derived export artifact for downstream compatibility; "
                    "not a separately authored pedagogical source of truth."
                ),
            }
        ),
        LearnerGoalProfile.model_validate(
            {
                "profile_id": "lp_refresher",
                "name": "refresher",
                "goal_statement": graph.final_goal,
                "assumed_known_skills": sorted(skill_id for skill_id in all_skill_ids if skill_id not in high_depth_skill_ids),
                "target_skills": all_skill_ids,
                "priority_misconceptions": priority_misconceptions,
                "notes": (
                    "Deterministic derived export artifact for downstream compatibility; "
                    "not a separately authored pedagogical source of truth."
                ),
            }
        ),
    ]
    return {
        "domain_id": graph.domain_id,
        "version": graph.version,
        "derived": True,
        "profiles": [profile.model_dump() for profile in profiles],
    }


def compute_stage_metrics(
    graph: GraphArtifact,
    assets: AssetsArtifact,
    critique: CritiqueArtifact | None = None,
) -> dict[str, Any]:
    objective_ids_with_assets = {objective_id for asset in assets.assets for objective_id in asset.objective_ids}
    objective_ids_with_evidence = {
        objective.objective_id for objective in graph.learning_objectives if objective.evidence_ids
    }
    skill_ids_with_assets = {skill_id for asset in assets.assets for skill_id in asset.skill_ids}

    unresolved_blocking, unresolved_warnings = _unresolved_issue_counts(critique)
    low_confidence_ids = {
        mark.object_id for mark in graph.confidence_marks if mark.confidence == "low"
    }
    repaired_placeholder_count = len([asset for asset in assets.assets if asset.source_origin == "repaired"])

    objective_count = len(graph.learning_objectives)
    skill_count = len(graph.skill_nodes)
    return {
        "node_count": (
            len(graph.skill_nodes)
            + len(graph.learning_objectives)
            + len(graph.misconceptions)
            + len(graph.mastery_evidence)
            + len(assets.assets)
        ),
        "edge_count": len(graph.prerequisite_edges),
        "issue_count": len(critique.issues) if critique is not None else 0,
        "skill_count": skill_count,
        "objective_count": objective_count,
        "misconception_count": len(graph.misconceptions),
        "evidence_count": len(graph.mastery_evidence),
        "asset_count": len(assets.assets),
        "objective_coverage_ratio": _safe_ratio(len(objective_ids_with_assets), objective_count),
        "evidence_coverage_ratio": _safe_ratio(len(objective_ids_with_evidence), objective_count),
        "core_skill_asset_coverage_ratio": _safe_ratio(len(skill_ids_with_assets), skill_count),
        "unresolved_blocking_issues": unresolved_blocking,
        "unresolved_warnings": unresolved_warnings,
        "low_confidence_count": len(low_confidence_ids),
        "repaired_placeholder_count": repaired_placeholder_count,
    }


def build_export_summary(
    run_dir: str | Path,
    evaluation: dict[str, Any],
    reference_eval: dict[str, Any] | None = None,
) -> dict[str, Any]:
    run_path = Path(run_dir)
    graph, assets, critique, _ = load_final_artifacts(run_path)
    file_presence = {name: (run_path / name).exists() for name in EXPORT_REQUIRED_FILES}
    release_checklist = evaluation["release_checklist"]

    payload = {
        "run_id": run_path.name,
        "domain_id": graph.domain_id,
        "bundle_valid": release_checklist["bundle_valid"],
        "launchable": release_checklist["launchable"],
        "launch_blockers": release_checklist["launch_blockers"],
        "gate_status": release_checklist["gate_status"],
        "gate_pass": release_checklist["gate_pass"],
        "pedagogical_review_needed": release_checklist["pedagogical_review_needed"],
        "files": file_presence,
        "metrics": compute_stage_metrics(graph, assets, critique),
        "critical_coverage": evaluation["metrics"]["critical_coverage"],
        "unsupported_high_confidence_additions": evaluation["metrics"]["supporting_leaf_metrics"][
            "UnsupportedHighConfidenceAdditionRate"
        ],
        "confidence_reconciliation": evaluation["metrics"]["confidence_reconciliation"],
        "iws": evaluation["iws"],
    }
    if reference_eval is not None:
        payload["reference_summary"] = {
            "weak_gold": reference_eval.get("weak_gold"),
            "final_stage": reference_eval.get("stages", {}).get("final"),
        }
    return payload


def build_release_checklist(
    run_dir: str | Path,
    *,
    required_items_path: str | Path | None = None,
    thresholds_path: str | Path | None = None,
    compare_run_dir: str | Path | None = None,
    reconciliation_mode: str = "strict_block",
) -> dict[str, Any]:
    from src.eval.no_gold_eval import evaluate_no_gold_run

    evaluation = evaluate_no_gold_run(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        compare_run_dir=compare_run_dir,
        reconciliation_mode=reconciliation_mode,
    )
    return evaluation["release_checklist"]


def export_completeness_score(run_dir: str | Path, required_files: list[str] | None = None) -> float:
    run_path = Path(run_dir)
    files = required_files or EXPORT_REQUIRED_FILES
    present_count = len([name for name in files if (run_path / name).exists()])
    return _safe_ratio(present_count, len(files))


def validate_final_stage(run_dir: str | Path) -> list[str]:
    run_path = Path(run_dir)
    issues: list[str] = []
    missing_files = [name for name in FINAL_REQUIRED_FILES if not (run_path / name).exists()]
    issues.extend(f"missing_file:{name}" for name in missing_files)
    if missing_files:
        return issues

    try:
        graph, assets, critique, _ = load_final_artifacts(run_path)
    except Exception as exc:  # pragma: no cover - surfaced in callers/tests via message
        return [f"schema_validation_failed:{exc}"]

    issues.extend(f"integrity:{issue.code}" for issue in validate_graph_artifacts(graph, assets))
    unresolved_blocking_count, _ = _unresolved_issue_counts(critique)
    if unresolved_blocking_count:
        issues.append("unresolved_blocking_issues")
    if _out_of_scope_skill_ids(graph):
        issues.append("out_of_scope_final_skills")
    return issues


def write_json(path: str | Path, payload: dict[str, Any] | list[dict[str, Any]]) -> Path:
    output_path = Path(path)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator


def _unresolved_issue_counts(critique: CritiqueArtifact | None) -> tuple[int, int]:
    if critique is None:
        return 0, 0
    unresolved = [issue for issue in critique.issues if issue.status not in RESOLVED_ISSUE_STATUSES]
    blocking_count = len([issue for issue in unresolved if issue.severity == "high"])
    warning_count = len([issue for issue in unresolved if issue.severity != "high"])
    return blocking_count, warning_count


def _out_of_scope_skill_ids(graph: GraphArtifact) -> list[str]:
    out_of_scope_ids: list[str] = []
    for skill in graph.skill_nodes:
        searchable_text = f"{skill.skill_id} {skill.name} {skill.description}".lower()
        if any(term in searchable_text for term in OUT_OF_SCOPE_TERMS):
            out_of_scope_ids.append(skill.skill_id)
    return sorted(out_of_scope_ids)
