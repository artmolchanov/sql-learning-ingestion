from __future__ import annotations

from pathlib import Path

from src.export.summary import (
    build_export_summary,
    build_profiles_payload,
    build_release_checklist,
    export_completeness_score,
    load_final_artifacts,
    write_json,
)
from src.models.export import ExportArtifact


def build_export_bundle(run_dir: str | Path) -> dict:
    run_path = Path(run_dir)
    graph, _, _, _ = load_final_artifacts(run_path)

    profiles_payload = build_profiles_payload(graph)
    profiles_path = write_json(run_path / "profiles.json", profiles_payload)

    provisional_score = export_completeness_score(run_path)
    provisional_checklist = build_release_checklist(
        run_path,
        export_completeness_score=provisional_score,
    )
    summary_payload = build_export_summary(
        run_path,
        bundle_valid=provisional_checklist["bundle_valid"],
        launchable=provisional_checklist["launchable"],
        launch_blockers=provisional_checklist["launch_blockers"],
    )
    summary_path = write_json(run_path / "export_summary.json", summary_payload)

    final_score = export_completeness_score(run_path)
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

    final_checklist = build_release_checklist(
        run_path,
        export_completeness_score=final_score,
    )
    final_summary_payload = build_export_summary(
        run_path,
        bundle_valid=final_checklist["bundle_valid"],
        launchable=final_checklist["launchable"],
        launch_blockers=final_checklist["launch_blockers"],
    )
    write_json(summary_path, final_summary_payload)

    return {
        "profiles_path": profiles_path.name,
        "summary_path": summary_path.name,
        "bundle_path": manifest_path.name,
        "bundle_valid": final_checklist["bundle_valid"],
        "launchable": final_checklist["launchable"],
    }
