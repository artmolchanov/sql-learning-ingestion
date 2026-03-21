from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer

from src.eval.compare import compare_run_to_gold
from src.eval.report import write_eval_report
from src.export.bundle import build_export_bundle
from src.export.mermaid import render_mermaid_skill_graph
from src.export.summary import build_release_checklist, export_completeness_score
from src.export.visual_graph import build_visual_graph_payload
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact


app = typer.Typer(add_completion=False)

STAGE_FILES = {
    "draft": ("graph_draft.json", "assets_draft.json", "critique.json"),
    "repaired": ("graph_draft_repaired.json", "assets_draft_repaired.json", "critique.json"),
    "final": ("graph_final.json", "assets_final.json", "critique_final.json"),
}


def eval_run(run_dir: str | Path, gold_dir: str | Path) -> dict[str, Any]:
    run_path = Path(run_dir)
    build_export_bundle(run_path)

    report = compare_run_to_gold(run_path, gold_dir)
    release_checklist = build_release_checklist(
        run_path,
        export_completeness_score=export_completeness_score(run_path),
        critical_objective_recall=report["release_checklist"]["critical_objective_recall"],
        critical_misconception_recall=report["release_checklist"]["critical_misconception_recall"],
    )
    report["release_checklist"] = release_checklist
    (run_path / "release_checklist.json").write_text(json.dumps(release_checklist, indent=2), encoding="utf-8")

    visual_paths = _write_visual_exports(run_path, release_checklist)
    report_paths = write_eval_report(run_path, report)
    return {"report": report_paths, "visuals": visual_paths, "release_checklist": "release_checklist.json"}


def _write_visual_exports(run_path: Path, release_checklist: dict[str, Any]) -> list[str]:
    written_paths: list[str] = []
    for stage, file_names in STAGE_FILES.items():
        graph_path, assets_path, critique_path = [run_path / name for name in file_names]
        if not graph_path.exists() or not assets_path.exists():
            continue
        graph = GraphArtifact.model_validate_and_schema(_read_json(graph_path))
        assets = AssetsArtifact.model_validate_and_schema(_read_json(assets_path))
        critique = (
            CritiqueArtifact.model_validate_and_schema(_read_json(critique_path))
            if critique_path.exists()
            else None
        )
        visual_payload = build_visual_graph_payload(
            stage=stage,
            generated_from=[graph_path.name, assets_path.name] + ([critique_path.name] if critique_path.exists() else []),
            graph=graph,
            assets=assets,
            critique=critique,
            launch_blockers=(release_checklist["launch_blockers"] if stage == "final" else None),
        )
        visual_path = run_path / f"visual_graph_{stage}.json"
        visual_path.write_text(json.dumps(visual_payload, indent=2), encoding="utf-8")
        written_paths.append(visual_path.name)

        mermaid_path = run_path / f"graph_{stage}.mmd"
        mermaid_path.write_text(render_mermaid_skill_graph(visual_payload), encoding="utf-8")
        written_paths.append(mermaid_path.name)
    return written_paths


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


@app.command()
def main(
    run_dir: Path = typer.Option(..., "--run-dir"),
    gold_dir: Path = typer.Option(..., "--gold-dir"),
) -> None:
    outputs = eval_run(run_dir, gold_dir)
    typer.echo(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    app()
