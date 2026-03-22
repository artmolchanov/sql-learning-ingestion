from __future__ import annotations

import json
from pathlib import Path

from src.eval.coverage_checks import evaluate_required_coverage
from src.graph.integrity import validate_graph_artifacts
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact


RESOLVED_ISSUE_STATUSES = {"closed", "repaired", "rejected"}
INTEGRITY_TO_ISSUE_TYPES = {
    "missing_skill_ref": {"graph_integrity"},
    "missing_objective_ref": {"graph_integrity"},
    "missing_asset_ref": {"graph_integrity"},
    "missing_misconception_ref": {"graph_integrity"},
    "missing_evidence_ref": {"graph_integrity"},
    "missing_confidence_target": {"graph_integrity"},
    "duplicate_id": {"graph_integrity"},
    "prerequisite_cycle": {"graph_integrity", "wrong_prereq_direction"},
    "objective_missing_asset": {"asset_gap"},
    "objective_missing_evidence": {"missing_evidence"},
    "high_severity_misconception_missing_remediation": {"asset_gap"},
    "core_skill_missing_teaching_asset": {"asset_gap"},
}


def evaluate_operational_leverage(run_dir: str | Path, thresholds: dict) -> dict:
    metrics_path = Path(run_dir) / "run_operational_metrics.json"
    if not metrics_path.exists():
        return _metric(
            None,
            "unavailable",
            notes="run_operational_metrics.json is not present, so observed human touch time is unavailable.",
        )

    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    observed = payload.get("human_touch_time_per_run")
    baseline = payload.get(
        "baseline_human_touch_time_per_run", thresholds.get("baseline_human_touch_time_per_run")
    )
    if observed is None or baseline in {None, 0}:
        return _metric(
            None,
            "unavailable",
            notes="Human touch timing exists but is missing observed or baseline values.",
        )

    value = max(0.0, min(1.0, 1 - (observed / baseline)))
    return _metric(
        value,
        "measured",
        observed_human_touch_time_per_run=observed,
        baseline_human_touch_time_per_run=baseline,
    )


def evaluate_critique_precision(critique: CritiqueArtifact | None) -> dict:
    if critique is None or not critique.issues:
        return _metric(
            None,
            "unavailable",
            notes="Critique issue precision fallback is unavailable because no critique issues were recorded.",
        )

    resolved_count = len([issue for issue in critique.issues if issue.status in RESOLVED_ISSUE_STATUSES])
    total_count = len(critique.issues)
    return _metric(
        resolved_count / total_count,
        "approximated",
        notes="Fallback approximation based on issue closure/repair outcome, not human-reviewed acceptance truth.",
        resolved_issue_count=resolved_count,
        total_issue_count=total_count,
    )


def evaluate_major_issue_detection_rate(
    graph: GraphArtifact | None,
    assets: AssetsArtifact | None,
    critique: CritiqueArtifact | None,
    required_items: dict | None,
) -> dict:
    if graph is None or assets is None or critique is None or required_items is None:
        return _metric(
            None,
            "unavailable",
            notes="Draft artifacts or required coverage registry are unavailable, so major issue detection cannot be measured.",
            covered_major_issue_count=0,
            total_major_issue_count=0,
            uncovered_major_issues=[],
        )

    expected_major_issues = _expected_major_issues(graph, assets, critique, required_items)
    total_count = len(expected_major_issues)
    covered = [item for item in expected_major_issues if item["covered"]]
    uncovered = [item for item in expected_major_issues if not item["covered"]]
    value = (len(covered) / total_count) if total_count else None
    return _metric(
        value,
        "measured" if total_count else "unavailable",
        notes=None if total_count else "No deterministic major issues were present in the evaluated draft.",
        covered_major_issue_count=len(covered),
        total_major_issue_count=total_count,
        uncovered_major_issues=uncovered,
    )


def evaluate_clarification_metrics(run_dir: str | Path) -> dict[str, dict]:
    run_path = Path(run_dir)
    patch_path = run_path / "oracle_answers_applied.json"
    if not patch_path.exists():
        unavailable = _metric(
            None,
            "unavailable",
            notes="oracle_answers_applied.json is not present, so clarification efficiency cannot be measured.",
        )
        return {
            "ClarificationYieldRate": unavailable,
            "RedundantQuestionRate": unavailable,
        }

    payload = json.loads(patch_path.read_text(encoding="utf-8"))
    patch_log = payload.get("patch_log", [])
    answered_count = len(payload.get("answers", []))
    if answered_count == 0:
        unavailable = _metric(
            None,
            "unavailable",
            notes="No oracle answers were applied in this run.",
        )
        return {
            "ClarificationYieldRate": unavailable,
            "RedundantQuestionRate": unavailable,
        }

    yielded = 0
    redundant = 0
    for entry in patch_log:
        changed_ids = entry.get("changed_object_ids", [])
        before_status = entry.get("before", {}).get("issue_status")
        after_status = entry.get("after", {}).get("issue_status")
        improved_status = before_status != after_status and after_status in RESOLVED_ISSUE_STATUSES
        if changed_ids and improved_status:
            yielded += 1
        if not changed_ids and not improved_status:
            redundant += 1

    return {
        "ClarificationYieldRate": _metric(
            yielded / answered_count,
            "measured",
            answered_question_count=answered_count,
            yielded_question_count=yielded,
        ),
        "RedundantQuestionRate": _metric(
            redundant / answered_count,
            "measured",
            answered_question_count=answered_count,
            redundant_question_count=redundant,
        ),
    }


def _expected_major_issues(
    graph: GraphArtifact,
    assets: AssetsArtifact,
    critique: CritiqueArtifact,
    required_items: dict,
) -> list[dict]:
    issue_targets: dict[str, set[str]] = {}
    for issue in critique.issues:
        issue_targets.setdefault(issue.issue_type, set()).update(issue.target_object_ids)

    required_coverage = evaluate_required_coverage(graph, required_items)
    expectations: list[dict] = []

    for slot in required_coverage["details"].get("required_objective_slots", []):
        if slot["covered"]:
            continue
        expectations.append(
            {
                "major_issue_id": slot["slot_id"],
                "source": "required_objective_slots",
                "expected_issue_types": ["missing_objective"],
                "covered": slot["skill_id"] in issue_targets.get("missing_objective", set()),
                "target_id": slot["skill_id"],
            }
        )
    for slot in required_coverage["details"].get("required_misconception_families", []):
        if slot["covered"]:
            continue
        expectations.append(
            {
                "major_issue_id": slot["slot_id"],
                "source": "required_misconception_families",
                "expected_issue_types": ["missing_misconception"],
                "covered": slot["skill_id"] in issue_targets.get("missing_misconception", set()),
                "target_id": slot["skill_id"],
            }
        )
    for slot in required_coverage["details"].get("required_mastery_evidence_slots", []):
        if slot["covered"]:
            continue
        expectations.append(
            {
                "major_issue_id": slot["slot_id"],
                "source": "required_mastery_evidence_slots",
                "expected_issue_types": ["missing_evidence"],
                "covered": slot["skill_id"] in issue_targets.get("missing_evidence", set()),
                "target_id": slot["skill_id"],
            }
        )

    for integrity_issue in validate_graph_artifacts(graph, assets):
        expected_types = INTEGRITY_TO_ISSUE_TYPES.get(integrity_issue.code)
        if not expected_types:
            continue
        target_id = integrity_issue.object_id
        covered = any(
            target_id in issue_targets.get(issue_type, set()) if target_id is not None else False
            for issue_type in expected_types
        )
        expectations.append(
            {
                "major_issue_id": f"{integrity_issue.code}:{target_id or 'global'}",
                "source": "deterministic_integrity",
                "expected_issue_types": sorted(expected_types),
                "covered": covered,
                "target_id": target_id,
            }
        )

    return expectations


def _metric(value, status: str, **extra) -> dict:
    return {"value": value, "status": status, **extra}
