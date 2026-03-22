from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_eval_report(run_dir: str | Path, report: dict[str, Any]) -> dict[str, str]:
    run_path = Path(run_dir)
    json_path = run_path / "eval_report.json"
    markdown_path = run_path / "eval_report.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown_path.write_text(render_eval_markdown(report), encoding="utf-8")
    return {"json_path": json_path.name, "markdown_path": markdown_path.name}


def render_eval_markdown(report: dict[str, Any]) -> str:
    primary_eval = report["primary_eval"]
    release_checklist = primary_eval["release_checklist"]
    lines = [
        "# Eval Report",
        "",
        f"- Run: `{report['run_id']}`",
        f"- Evaluation mode: `{report['evaluation_mode']}`",
        f"- Launchable: `{release_checklist['launchable']}`",
        f"- Bundle valid: `{release_checklist['bundle_valid']}`",
        f"- Gate status: `{release_checklist['gate_status']}`",
        f"- Pedagogical review needed: `{primary_eval['pedagogical_review_needed']}`",
        "",
        "## Primary No-Gold Eval",
        "",
        f"- Gate pass: `{primary_eval['gate']['gate_pass']}`",
        f"- IWS: `{_fmt(primary_eval['iws']['iws_value'])}`",
        f"- IWS mode: `{primary_eval['iws']['iws_mode']}`",
        f"- Included leaf metrics: `{', '.join(primary_eval['iws']['included_leaf_metrics']) or 'none'}`",
        f"- Missing leaf metrics: `{', '.join(primary_eval['iws']['missing_leaf_metrics']) or 'none'}`",
        "",
        "## Stage Metrics",
    ]
    for stage in ["draft", "repaired", "final"]:
        payload = primary_eval["stage_metrics"].get(stage, {})
        if not payload.get("available"):
            lines.extend([f"### {stage.title()}", "", "- unavailable", ""])
            continue
        structural = payload["structural_metrics"]
        lines.extend(
            [
                f"### {stage.title()}",
                "",
                f"- Node count: `{structural['node_count']}`",
                f"- Edge count: `{structural['edge_count']}`",
                f"- Unresolved blockers: `{structural['unresolved_blocking_issues']}`",
                f"- Objective coverage ratio: `{_fmt(structural['objective_coverage_ratio'])}`",
                "",
            ]
        )

    lines.extend(
        [
            "## Release",
            "",
            f"- Launch blockers: `{', '.join(release_checklist['launch_blockers']) or 'none'}`",
            f"- Gate missing checks: `{', '.join(release_checklist['gate_missing_checks']) or 'none'}`",
            "",
        ]
    )
    reference_eval = report.get("reference_eval")
    if reference_eval is not None:
        lines.extend(
            [
                "## Reference Eval",
                "",
                f"- Weak gold: `{reference_eval.get('weak_gold', False)}`",
            ]
        )
        final_stage = reference_eval["stages"].get("final", {})
        if final_stage.get("available"):
            lines.extend(
                [
                    f"- Final node F1: `{_fmt(final_stage['node_metrics']['overall']['f1'])}`",
                    f"- Final edge F1: `{_fmt(final_stage['edge_metrics']['f1'])}`",
                    f"- Critical objective recall: `{_fmt(final_stage['critical_objective_recall'])}`",
                    f"- Critical misconception recall: `{_fmt(final_stage['critical_misconception_recall'])}`",
                    f"- Improvement detected: `{reference_eval['ablation_recovery']['improvement_detected']}`",
                    f"- Material improvement: `{reference_eval['ablation_recovery']['material_improvement']}`",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "## Reference Eval",
                "",
                "- unavailable",
                "",
            ]
        )

    lines.extend(
        [
            "## Metric Provenance",
            "",
        ]
    )
    for metric_name, metric in primary_eval["metrics"]["supporting_leaf_metrics"].items():
        lines.append(f"- {metric_name}: `{metric['status']}`")
    lines.append("")
    return "\n".join(lines)


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)
