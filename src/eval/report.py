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
    lines = [
        "# Eval Report",
        "",
        f"- Run: `{report['run_id']}`",
        f"- Weak gold: `{report.get('weak_gold', False)}`",
        f"- Launchable: `{report['release_checklist']['launchable']}`",
        f"- Bundle valid: `{report['release_checklist']['bundle_valid']}`",
        "",
        "## Stage Metrics",
    ]
    for stage in ["draft", "repaired", "final"]:
        payload = report["stages"].get(stage, {})
        if not payload.get("available"):
            lines.extend([f"### {stage.title()}", "", "- unavailable", ""])
            continue
        node_f1 = _fmt(payload["node_metrics"]["overall"]["f1"])
        edge_f1 = _fmt(payload["edge_metrics"]["f1"])
        objective_recall = _fmt(payload["critical_objective_recall"])
        misconception_recall = _fmt(payload["critical_misconception_recall"])
        lines.extend(
            [
                f"### {stage.title()}",
                "",
                f"- Node F1: `{node_f1}`",
                f"- Edge F1: `{edge_f1}`",
                f"- Critical objective recall: `{objective_recall}`",
                f"- Critical misconception recall: `{misconception_recall}`",
                f"- Unresolved blockers: `{payload['structural_metrics']['unresolved_blocking_issues']}`",
                "",
            ]
        )

    lines.extend(
        [
            "## Recovery",
            "",
            f"- Improvement detected: `{report['ablation_recovery']['improvement_detected']}`",
            f"- Material improvement: `{report['ablation_recovery']['material_improvement']}`",
            "",
            "## Launch Blockers",
            "",
        ]
    )
    blockers = report["release_checklist"]["launch_blockers"]
    if blockers:
        lines.extend([f"- `{blocker}`" for blocker in blockers])
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)
