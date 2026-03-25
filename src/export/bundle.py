from __future__ import annotations

from pathlib import Path

from src.eval.no_gold_eval import evaluate_no_gold_run
from src.export.summary import (
    build_export_summary,
    build_profiles_payload,
    build_release_checklist,
    load_final_artifacts,
    write_json,
)
from src.models.export import ExportArtifact
from src.update.confidence_reconciliation import write_confidence_reconciliation_artifacts


def build_export_bundle(
    run_dir: str | Path,
    *,
    required_items_path: str | Path | None = None,
    thresholds_path: str | Path | None = None,
    reconciliation_mode: str = "strict_block",
) -> dict:
    run_path = Path(run_dir)
    graph, _, _, _ = load_final_artifacts(run_path)

    profiles_payload = build_profiles_payload(graph)
    profiles_path = write_json(run_path / "profiles.json", profiles_payload)

    evaluation = evaluate_no_gold_run(
        run_path,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode=reconciliation_mode,
    )
    reconciliation_paths = write_confidence_reconciliation_artifacts(
        run_path, evaluation["metrics"]["confidence_reconciliation"]
    )
    summary_payload = build_export_summary(run_path, evaluation)
    summary_path = write_json(run_path / "export_summary.json", summary_payload)

    manifest = ExportArtifact.model_validate_and_schema(
        {
            "export_id": f"export_{run_path.name.removeprefix('run_')}",
            "domain_id": graph.domain_id,
            "graph_file": "graph_final.json",
            "asset_file": "assets_final.json",
            "profiles_file": profiles_path.name,
            "issues_file": "critique_final.json",
            "trace_file": "trace.json",
            "summary": {
                "skill_count": len(graph.skill_nodes),
                "edge_count": len(graph.prerequisite_edges),
                "core_skill_asset_coverage": summary_payload["metrics"]["core_skill_asset_coverage_ratio"],
                "open_blocking_issues": summary_payload["metrics"]["unresolved_blocking_issues"],
            },
        }
    )
    manifest_path = write_json(run_path / "export_bundle.json", manifest.model_dump())

    final_evaluation = evaluate_no_gold_run(
        run_path,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode=reconciliation_mode,
    )
    final_checklist = build_release_checklist(
        run_path,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode=reconciliation_mode,
    )
    write_json(summary_path, build_export_summary(run_path, final_evaluation))

    return {
        "profiles_path": profiles_path.name,
        "summary_path": summary_path.name,
        "bundle_path": manifest_path.name,
        "confidence_reconciliation_path": reconciliation_paths["json_path"],
        "bundle_valid": final_checklist["bundle_valid"],
        "launchable": final_checklist["launchable"],
    }
