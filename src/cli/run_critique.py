from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import typer

from src.critique.deterministic import critique_graph_artifacts
from src.critique.repair import apply_safe_repairs
from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact
from src.models.trace import TraceArtifact


app = typer.Typer(add_completion=False)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def run_critique(
    run_dir: str | Path,
    graph_file: str = "graph_draft.json",
    assets_file: str = "assets_draft.json",
    now_fn=utc_now,
) -> Path:
    run_path = Path(run_dir)
    graph_path = run_path / graph_file
    assets_path = run_path / assets_file
    critique_path = run_path / "critique.json"
    repair_log_path = run_path / "repair_log.json"
    repaired_graph_path = run_path / "graph_draft_repaired.json"
    repaired_assets_path = run_path / "assets_draft_repaired.json"
    trace_path = run_path / "trace.json"

    graph = GraphArtifact.model_validate_and_schema(json.loads(graph_path.read_text(encoding="utf-8")))
    assets = AssetsArtifact.model_validate_and_schema(json.loads(assets_path.read_text(encoding="utf-8")))

    critique_started_at = now_fn()
    critique = critique_graph_artifacts(run_id=run_path.name, graph=graph, assets=assets)
    critique_ended_at = now_fn()

    repair_started_at = now_fn()
    repaired_graph, repaired_assets, repaired_critique, repair_log = apply_safe_repairs(graph, assets, critique)
    repair_ended_at = now_fn()

    critique_path.write_text(json.dumps(repaired_critique.model_dump(), indent=2), encoding="utf-8")
    repair_log_path.write_text(json.dumps(repair_log, indent=2), encoding="utf-8")
    repaired_graph_path.write_text(json.dumps(repaired_graph.model_dump(), indent=2), encoding="utf-8")
    repaired_assets_path.write_text(json.dumps(repaired_assets.model_dump(), indent=2), encoding="utf-8")
    _update_trace(
        trace_path=trace_path,
        run_id=run_path.name,
        critique_started_at=critique_started_at,
        critique_ended_at=critique_ended_at,
        repair_started_at=repair_started_at,
        repair_ended_at=repair_ended_at,
        graph_path=graph_path,
        assets_path=assets_path,
        critique_path=critique_path,
        repair_log_path=repair_log_path,
        repaired_graph_path=repaired_graph_path,
        repaired_assets_path=repaired_assets_path,
        issue_count=len(repaired_critique.issues),
        repair_count=len([entry for entry in repair_log if entry["status"] == "applied"]),
    )
    return run_path


def _update_trace(
    trace_path: Path,
    run_id: str,
    critique_started_at: datetime,
    critique_ended_at: datetime,
    repair_started_at: datetime,
    repair_ended_at: datetime,
    graph_path: Path,
    assets_path: Path,
    critique_path: Path,
    repair_log_path: Path,
    repaired_graph_path: Path,
    repaired_assets_path: Path,
    issue_count: int,
    repair_count: int,
) -> None:
    if trace_path.exists():
        trace_payload = json.loads(trace_path.read_text(encoding="utf-8"))
    else:
        trace_payload = {"run_id": run_id, "stages": []}

    trace_payload["run_id"] = run_id
    trace_payload.setdefault("stages", [])
    trace_payload["stages"].extend(
        [
            {
                "stage": "critique",
                "started_at": critique_started_at.isoformat(),
                "ended_at": critique_ended_at.isoformat(),
                "inputs": [graph_path.name, assets_path.name],
                "outputs": [critique_path.name],
                "warnings": [],
                "metrics": {"issue_count": issue_count},
            },
            {
                "stage": "repair",
                "started_at": repair_started_at.isoformat(),
                "ended_at": repair_ended_at.isoformat(),
                "inputs": [graph_path.name, assets_path.name, critique_path.name],
                "outputs": [repair_log_path.name, repaired_graph_path.name, repaired_assets_path.name],
                "warnings": [],
                "metrics": {"repair_count": repair_count},
            },
        ]
    )
    trace = TraceArtifact.model_validate_and_schema(trace_payload)
    trace_path.write_text(json.dumps(trace.model_dump(), indent=2), encoding="utf-8")


@app.command()
def main(
    run_dir: Path = typer.Option(..., "--run-dir"),
    graph_file: str = typer.Option("graph_draft.json", "--graph-file"),
    assets_file: str = typer.Option("assets_draft.json", "--assets-file"),
) -> None:
    run_critique(run_dir=run_dir, graph_file=graph_file, assets_file=assets_file)


if __name__ == "__main__":
    app()
