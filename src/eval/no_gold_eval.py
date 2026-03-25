from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config.loader import load_eval_thresholds_config, load_required_items_config
from src.critique.deterministic import OUT_OF_SCOPE_TERMS
from src.eval.coverage_checks import evaluate_required_coverage
from src.eval.integrity_checks import evaluate_structural_integrity
from src.eval.iws import combine_weighted_metrics, compute_iws
from src.eval.review_metrics import (
    evaluate_clarification_metrics,
    evaluate_critique_precision,
    evaluate_major_issue_detection_rate,
    evaluate_operational_leverage,
)
from src.eval.robustness import evaluate_rerun_stability, evaluate_unsupported_high_confidence_additions
from src.export.summary import compute_stage_metrics, export_completeness_score, load_final_artifacts
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from src.update.confidence_reconciliation import reconcile_graph_confidence


FINAL_REQUIRED_FILES = ("graph_final.json", "assets_final.json", "critique_final.json", "trace.json")
STAGE_FILES = {
    "draft": ("graph_draft.json", "assets_draft.json", "critique.json"),
    "repaired": ("graph_draft_repaired.json", "assets_draft_repaired.json", "critique.json"),
    "final": ("graph_final.json", "assets_final.json", "critique_final.json"),
}
RESOLVED_ISSUE_STATUSES = {"closed", "repaired", "rejected"}


def evaluate_no_gold_run(
    run_dir: str | Path,
    *,
    required_items_path: str | Path | None = None,
    thresholds_path: str | Path | None = None,
    compare_run_dir: str | Path | None = None,
    reconciliation_mode: str = "strict_block",
) -> dict[str, Any]:
    run_path = Path(run_dir)
    required_items = load_required_items_config(required_items_path)
    thresholds = load_eval_thresholds_config(thresholds_path)

    graph = assets = critique = trace = None
    schema_valid = False
    final_load_error = None
    try:
        graph, assets, critique, trace = load_final_artifacts(run_path)
        schema_valid = True
    except Exception as exc:  # pragma: no cover - exercised through release checks and CLI behavior
        final_load_error = str(exc)

    structural_integrity = evaluate_structural_integrity(
        run_dir=run_path,
        graph=graph,
        assets=assets,
        schema_valid=schema_valid,
        export_completeness_threshold=thresholds["export_completeness_score_min"],
    )
    reconciliation = _reconcile_confidence(graph, reconciliation_mode)
    effective_graph = reconciliation["graph"]
    critical_coverage = evaluate_required_coverage(graph, required_items if graph is not None else required_items)
    unsupported_high_confidence = evaluate_unsupported_high_confidence_additions(effective_graph, assets)
    export_completeness = {
        "value": export_completeness_score(run_path),
        "status": "measured",
        "notes": None,
        "threshold": thresholds["export_completeness_score_min"],
    }

    gate = _build_gate_summary(
        structural_integrity=structural_integrity,
        critical_coverage=critical_coverage,
        unsupported_high_confidence=unsupported_high_confidence,
        export_completeness=export_completeness,
        thresholds=thresholds,
    )

    draft_graph, draft_assets, draft_critique = _load_stage_artifacts(run_path, "draft")
    stage_metrics = _stage_metrics(run_path)
    operational_leverage = evaluate_operational_leverage(run_path, thresholds)
    critique_precision = evaluate_critique_precision(draft_critique or critique)
    major_issue_detection = evaluate_major_issue_detection_rate(
        draft_graph, draft_assets, draft_critique, required_items
    )
    clarification_metrics = evaluate_clarification_metrics(run_path)
    rerun_stability = evaluate_rerun_stability(run_path, compare_run_dir)

    structural_validity_leaf = {
        "value": structural_integrity["value"],
        "status": structural_integrity["status"],
        "notes": structural_integrity.get("notes"),
    }
    critical_coverage_leaf = {
        "value": critical_coverage["score"],
        "status": critical_coverage["status"],
        "notes": critical_coverage.get("notes"),
    }
    critique_value = combine_weighted_metrics(
        "CritiqueValueScore",
        {
            "CritiqueAcceptedIssuePrecision": (0.7, critique_precision),
            "MajorIssueDetectionRate": (0.3, major_issue_detection),
        },
    )
    clarification_efficiency = combine_weighted_metrics(
        "ClarificationEfficiencyScore",
        {
            "ClarificationYieldRate": (0.7, clarification_metrics["ClarificationYieldRate"]),
            "RedundantQuestionRate": (
                0.3,
                _invert_metric(clarification_metrics["RedundantQuestionRate"], "1 - RedundantQuestionRate"),
            ),
        },
    )
    robustness_score = combine_weighted_metrics(
        "RobustnessScore",
        {
            "RerunStability": (0.5, rerun_stability),
            "UnsupportedHighConfidenceAdditionRate": (
                0.5,
                _invert_metric(
                    unsupported_high_confidence,
                    "1 - UnsupportedHighConfidenceAdditionRate",
                ),
            ),
        },
    )
    primary_leaf_metrics = {
        "OperationalLeverageScore": operational_leverage,
        "StructuralValidityScore": structural_validity_leaf,
        "CriticalCoverageScore": critical_coverage_leaf,
        "CritiqueValueScore": critique_value,
        "ClarificationEfficiencyScore": clarification_efficiency,
        "RobustnessScore": robustness_score,
    }
    iws = compute_iws(
        gate_pass=gate["gate_pass"],
        thresholds=thresholds,
        primary_leaf_metrics=primary_leaf_metrics,
    )

    release_checklist = build_release_checklist_payload(
        run_dir=run_path,
        gate=gate,
        structural_integrity=structural_integrity,
        critical_coverage=critical_coverage,
        unsupported_high_confidence=unsupported_high_confidence,
        confidence_reconciliation=reconciliation["report"],
        export_completeness=export_completeness,
        critique=critique,
        graph=effective_graph,
        final_load_error=final_load_error,
    )

    pedagogical_review_needed = release_checklist["pedagogical_review_needed"]
    return {
        "run_id": run_path.name,
        "evaluation_mode": "no_gold_primary",
        "gate": gate,
        "iws": iws,
        "metrics": {
            "primary_leaf_metrics": primary_leaf_metrics,
            "supporting_leaf_metrics": {
                "CritiqueAcceptedIssuePrecision": critique_precision,
                "MajorIssueDetectionRate": major_issue_detection,
                "ClarificationYieldRate": clarification_metrics["ClarificationYieldRate"],
                "RedundantQuestionRate": clarification_metrics["RedundantQuestionRate"],
                "RerunStability": rerun_stability,
                "UnsupportedHighConfidenceAdditionRate": unsupported_high_confidence,
            },
            "structural_integrity": structural_integrity,
            "critical_coverage": critical_coverage,
            "export_completeness": export_completeness,
            "confidence_reconciliation": reconciliation["report"],
        },
        "stage_metrics": stage_metrics,
        "release_checklist": release_checklist,
        "pedagogical_review_needed": pedagogical_review_needed,
    }


def _reconcile_confidence(graph: GraphArtifact | None, reconciliation_mode: str) -> dict[str, Any]:
    if graph is None:
        return {
            "graph": None,
            "report": {
                "mode": reconciliation_mode,
                "status": "unavailable",
                "notes": "Final graph is unavailable, so confidence reconciliation did not run.",
                "unsupported_high_confidence_count": 0,
                "supported_high_confidence_count": 0,
                "unsupported_high_confidence_value": 0.0,
                "demoted_object_ids": [],
                "supported_items": [],
                "unsupported_items": [],
                "effective_graph_changed": False,
                "effective_graph_mode": "unavailable",
            },
        }

    reconciled_graph, report = reconcile_graph_confidence(graph, mode=reconciliation_mode)
    report["status"] = "measured"
    report["notes"] = (
        "Strict block preserves unsupported high-confidence items as blockers. "
        "Safe demote lowers unsupported high confidence to medium before no-gold gate evaluation."
    )
    return {"graph": reconciled_graph, "report": report}


def build_release_checklist_payload(
    *,
    run_dir: str | Path,
    gate: dict[str, Any],
    structural_integrity: dict[str, Any],
    critical_coverage: dict[str, Any],
    unsupported_high_confidence: dict[str, Any],
    confidence_reconciliation: dict[str, Any],
    export_completeness: dict[str, Any],
    critique: CritiqueArtifact | None,
    graph: GraphArtifact | None,
    final_load_error: str | None = None,
) -> dict[str, Any]:
    run_path = Path(run_dir)
    missing_files = [name for name in FINAL_REQUIRED_FILES if not (run_path / name).exists()]
    structural_subchecks = structural_integrity["subchecks"]
    bundle_valid = (
        not missing_files
        and structural_subchecks["schema_valid"]["passed"] is True
        and structural_subchecks["referential_integrity"]["passed"] is True
        and structural_subchecks["legal_edge_types"]["passed"] is True
        and structural_subchecks["no_illegal_prerequisite_cycles"]["passed"] is True
    )

    unresolved_blocking_count, unresolved_warning_count = _unresolved_issue_counts(critique)
    out_of_scope_skill_ids = _out_of_scope_skill_ids(graph)
    repaired_placeholder_count = 0
    if run_path.joinpath("assets_final.json").exists():
        try:
            assets_payload = json.loads((run_path / "assets_final.json").read_text(encoding="utf-8"))
            repaired_placeholder_count = len(
                [asset for asset in assets_payload.get("assets", []) if asset.get("source_origin") == "repaired"]
            )
        except Exception:
            repaired_placeholder_count = 0

    launch_blockers: list[str] = []
    if missing_files:
        launch_blockers.extend(f"missing_file:{name}" for name in missing_files)
    if final_load_error is not None:
        launch_blockers.append("schema_validation_failed")
    if structural_subchecks["referential_integrity"]["passed"] is False:
        launch_blockers.append("referential_integrity_failure")
    if structural_subchecks["legal_edge_types"]["passed"] is False:
        launch_blockers.append("illegal_edge_types")
    if structural_subchecks["no_illegal_prerequisite_cycles"]["passed"] is False:
        launch_blockers.append("prerequisite_cycle")
    if gate["gate_status"] == "indeterminate":
        launch_blockers.append("gate_indeterminate")
    if gate["critical_checks"]["StructuralIntegrityPassRate"]["available"] and not gate["critical_checks"]["StructuralIntegrityPassRate"]["passed"]:
        launch_blockers.append("structural_integrity_gate_failed")
    if gate["critical_checks"]["CriticalCoverageScore"]["available"] and not gate["critical_checks"]["CriticalCoverageScore"]["passed"]:
        launch_blockers.append("insufficient_critical_coverage")
    if gate["critical_checks"]["UnsupportedHighConfidenceAdditionRate"]["available"] and not gate["critical_checks"]["UnsupportedHighConfidenceAdditionRate"]["passed"]:
        launch_blockers.append("unsupported_high_confidence_additions")
    if gate["critical_checks"]["ExportCompletenessScore"]["available"] and not gate["critical_checks"]["ExportCompletenessScore"]["passed"]:
        launch_blockers.append("export_incomplete")
    if unresolved_blocking_count > 0:
        launch_blockers.append("unresolved_blocking_issues")
    if out_of_scope_skill_ids:
        launch_blockers.append("out_of_scope_final_skills")

    pedagogical_review_needed = unresolved_warning_count > 0 or repaired_placeholder_count > 0
    launchable = bundle_valid and gate["gate_status"] == "pass" and not launch_blockers

    return {
        "run_id": run_path.name,
        "bundle_valid": bundle_valid,
        "launchable": launchable,
        "gate_status": gate["gate_status"],
        "gate_pass": gate["gate_pass"],
        "gate_missing_checks": gate["gate_missing_checks"],
        "schema_valid": structural_subchecks["schema_valid"]["passed"] is True,
        "referential_integrity_valid": structural_subchecks["referential_integrity"]["passed"] is True,
        "legal_edge_types_valid": structural_subchecks["legal_edge_types"]["passed"] is True,
        "no_illegal_cycles": structural_subchecks["no_illegal_prerequisite_cycles"]["passed"] is True,
        "structural_subchecks": structural_subchecks,
        "critical_coverage": {
            "score": critical_coverage["score"],
            "covered_count": critical_coverage["covered_count"],
            "total_count": critical_coverage["total_count"],
            "missing_slots": critical_coverage["missing_slots"],
            "details": critical_coverage["details"],
        },
        "unsupported_high_confidence_additions": unsupported_high_confidence,
        "confidence_reconciliation": confidence_reconciliation,
        "blocking_issue_count": unresolved_blocking_count,
        "unresolved_warning_count": unresolved_warning_count,
        "export_completeness_score": export_completeness["value"],
        "pedagogical_review_needed": pedagogical_review_needed,
        "pedagogical_review_notes": (
            "Initial bounded heuristic based on unresolved warning issues and repaired placeholder assets; "
            "not a complete pedagogical evaluator."
        ),
        "launch_blockers": sorted(set(launch_blockers)),
    }


def _load_stage_artifacts(
    run_path: Path, stage: str
) -> tuple[GraphArtifact | None, AssetsArtifact | None, CritiqueArtifact | None]:
    graph_file, assets_file, critique_file = STAGE_FILES[stage]
    graph_path = run_path / graph_file
    assets_path = run_path / assets_file
    critique_path = run_path / critique_file
    if not graph_path.exists() or not assets_path.exists():
        return None, None, None

    graph = GraphArtifact.model_validate_and_schema(json.loads(graph_path.read_text(encoding="utf-8")))
    assets = AssetsArtifact.model_validate_and_schema(json.loads(assets_path.read_text(encoding="utf-8")))
    critique = (
        CritiqueArtifact.model_validate_and_schema(json.loads(critique_path.read_text(encoding="utf-8")))
        if critique_path.exists()
        else None
    )
    return graph, assets, critique


def _stage_metrics(run_path: Path) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for stage in STAGE_FILES:
        graph, assets, critique = _load_stage_artifacts(run_path, stage)
        if graph is None or assets is None:
            payload[stage] = {"available": False}
            continue
        payload[stage] = {"available": True, "structural_metrics": compute_stage_metrics(graph, assets, critique)}
    return payload


def _build_gate_summary(
    *,
    structural_integrity: dict,
    critical_coverage: dict,
    unsupported_high_confidence: dict,
    export_completeness: dict,
    thresholds: dict,
) -> dict:
    critical_checks = {
        "StructuralIntegrityPassRate": _threshold_check(
            value=structural_integrity["value"],
            status=structural_integrity["status"],
            threshold=thresholds["structural_integrity_pass_rate_min"],
            notes=structural_integrity.get("notes"),
            unavailable_children=structural_integrity.get("unavailable_checks", []),
        ),
        "CriticalCoverageScore": _threshold_check(
            value=critical_coverage["score"],
            status=critical_coverage["status"],
            threshold=thresholds["critical_coverage_score_min"],
            notes=critical_coverage.get("notes"),
        ),
        "UnsupportedHighConfidenceAdditionRate": _threshold_check(
            value=unsupported_high_confidence["value"],
            status=unsupported_high_confidence["status"],
            threshold=thresholds["unsupported_high_confidence_addition_rate_max"],
            notes=unsupported_high_confidence.get("notes"),
            lower_is_better=True,
        ),
        "ExportCompletenessScore": _threshold_check(
            value=export_completeness["value"],
            status=export_completeness["status"],
            threshold=thresholds["export_completeness_score_min"],
            notes=export_completeness.get("notes"),
        ),
    }

    missing_checks = sorted(name for name, item in critical_checks.items() if not item["available"])
    if missing_checks:
        gate_status = "indeterminate"
    elif all(item["passed"] for item in critical_checks.values()):
        gate_status = "pass"
    else:
        gate_status = "fail"

    return {
        "gate_status": gate_status,
        "gate_pass": 1 if gate_status == "pass" else 0,
        "gate_missing_checks": missing_checks,
        "critical_checks": critical_checks,
    }


def _threshold_check(
    *,
    value: float | None,
    status: str,
    threshold: float,
    notes: str | None = None,
    lower_is_better: bool = False,
    unavailable_children: list[str] | None = None,
) -> dict:
    available = status != "unavailable" and value is not None
    passed = None
    if available:
        passed = value <= threshold if lower_is_better else value >= threshold
    return {
        "value": value,
        "threshold": threshold,
        "status": status,
        "available": available,
        "passed": passed,
        "notes": notes,
        "unavailable_children": unavailable_children or [],
    }


def _invert_metric(metric: dict, note_prefix: str) -> dict:
    if metric["status"] == "unavailable" or metric["value"] is None:
        return {"value": None, "status": "unavailable", "notes": metric.get("notes")}
    return {
        "value": 1 - metric["value"],
        "status": metric["status"],
        "notes": f"{note_prefix} derived from {metric.get('notes')}".rstrip(),
    }


def _unresolved_issue_counts(critique: CritiqueArtifact | None) -> tuple[int, int]:
    if critique is None:
        return 0, 0
    unresolved = [issue for issue in critique.issues if issue.status not in RESOLVED_ISSUE_STATUSES]
    blocking = len([issue for issue in unresolved if issue.severity == "high"])
    warnings = len([issue for issue in unresolved if issue.severity != "high"])
    return blocking, warnings


def _out_of_scope_skill_ids(graph: GraphArtifact | None) -> list[str]:
    if graph is None:
        return []
    out_of_scope: list[str] = []
    for skill in graph.skill_nodes:
        searchable_text = f"{skill.skill_id} {skill.name} {skill.description}".lower()
        if any(term in searchable_text for term in OUT_OF_SCOPE_TERMS):
            out_of_scope.append(skill.skill_id)
    return sorted(out_of_scope)
