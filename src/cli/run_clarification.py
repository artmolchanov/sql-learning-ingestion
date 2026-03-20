from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import typer

from src.clarify.oracle import load_oracle_answers
from src.clarify.questions import generate_clarification_questions
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from src.models.trace import TraceArtifact
from src.update.patcher import apply_oracle_answers


app = typer.Typer(add_completion=False)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def run_clarification(run_dir: str | Path, oracle_file: str | Path | None = None, now_fn=utc_now) -> Path:
    run_path = Path(run_dir)
    graph_path = _pick_existing(run_path, "graph_draft_repaired.json", "graph_draft.json")
    assets_path = _pick_existing(run_path, "assets_draft_repaired.json", "assets_draft.json")
    critique_path = run_path / "critique.json"
    clarification_path = run_path / "clarification_questions.json"
    trace_path = run_path / "trace.json"

    graph = GraphArtifact.model_validate_and_schema(json.loads(graph_path.read_text(encoding="utf-8")))
    assets = AssetsArtifact.model_validate_and_schema(json.loads(assets_path.read_text(encoding="utf-8")))
    critique = CritiqueArtifact.model_validate_and_schema(json.loads(critique_path.read_text(encoding="utf-8")))

    clarify_started_at = now_fn()
    questions = generate_clarification_questions(run_id=run_path.name, critique=critique, graph=graph, assets=assets)
    clarify_ended_at = now_fn()
    clarification_path.write_text(json.dumps(questions.model_dump(), indent=2), encoding="utf-8")

    update_outputs: list[str] = []
    update_metrics = {"answer_count": 0, "changed_object_count": 0, "closed_issue_count": 0}
    update_started_at = None
    update_ended_at = None
    if oracle_file is not None:
        update_started_at = now_fn()
        answers = load_oracle_answers(oracle_file, questions, expected_run_id=run_path.name)
        final_graph, final_assets, final_critique, patch_log = apply_oracle_answers(
            graph, assets, critique, questions, answers
        )
        update_ended_at = now_fn()

        patch_path = run_path / "oracle_answers_applied.json"
        final_graph_path = run_path / "graph_final.json"
        final_assets_path = run_path / "assets_final.json"
        final_critique_path = run_path / "critique_final.json"

        patch_path.write_text(
            json.dumps(
                {
                    "run_id": run_path.name,
                    "answers": answers.model_dump()["answers"],
                    "patch_log": patch_log,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        final_graph_path.write_text(json.dumps(final_graph.model_dump(), indent=2), encoding="utf-8")
        final_assets_path.write_text(json.dumps(final_assets.model_dump(), indent=2), encoding="utf-8")
        final_critique_path.write_text(json.dumps(final_critique.model_dump(), indent=2), encoding="utf-8")
        update_outputs = [
            patch_path.name,
            final_graph_path.name,
            final_assets_path.name,
            final_critique_path.name,
        ]
        update_metrics = {
            "answer_count": len(answers.answers),
            "changed_object_count": len(
                {
                    object_id
                    for entry in patch_log
                    for object_id in entry.get("changed_object_ids", [])
                }
            ),
            "closed_issue_count": len([issue for issue in final_critique.issues if issue.status == "closed"]),
        }

    _update_trace(
        trace_path=trace_path,
        run_id=run_path.name,
        clarify_started_at=clarify_started_at,
        clarify_ended_at=clarify_ended_at,
        clarification_path=clarification_path,
        graph_path=graph_path,
        assets_path=assets_path,
        critique_path=critique_path,
        question_count=len(questions.questions),
        update_started_at=update_started_at,
        update_ended_at=update_ended_at,
        oracle_file=Path(oracle_file) if oracle_file is not None else None,
        update_outputs=update_outputs,
        update_metrics=update_metrics,
    )
    return run_path


def _pick_existing(run_path: Path, preferred: str, fallback: str) -> Path:
    preferred_path = run_path / preferred
    if preferred_path.exists():
        return preferred_path
    return run_path / fallback


def _update_trace(
    *,
    trace_path: Path,
    run_id: str,
    clarify_started_at: datetime,
    clarify_ended_at: datetime,
    clarification_path: Path,
    graph_path: Path,
    assets_path: Path,
    critique_path: Path,
    question_count: int,
    update_started_at: datetime | None,
    update_ended_at: datetime | None,
    oracle_file: Path | None,
    update_outputs: list[str],
    update_metrics: dict[str, int],
) -> None:
    if trace_path.exists():
        trace_payload = json.loads(trace_path.read_text(encoding="utf-8"))
    else:
        trace_payload = {"run_id": run_id, "stages": []}

    trace_payload["run_id"] = run_id
    trace_payload.setdefault("stages", [])
    trace_payload["stages"].append(
        {
            "stage": "clarification",
            "started_at": clarify_started_at.isoformat(),
            "ended_at": clarify_ended_at.isoformat(),
            "inputs": [graph_path.name, assets_path.name, critique_path.name],
            "outputs": [clarification_path.name],
            "warnings": [],
            "metrics": {"question_count": question_count},
        }
    )
    if oracle_file is not None and update_started_at is not None and update_ended_at is not None:
        trace_payload["stages"].append(
            {
                "stage": "update",
                "started_at": update_started_at.isoformat(),
                "ended_at": update_ended_at.isoformat(),
                "inputs": [clarification_path.name, oracle_file.name],
                "outputs": update_outputs,
                "warnings": [],
                "metrics": update_metrics,
            }
        )
    trace = TraceArtifact.model_validate_and_schema(trace_payload)
    trace_path.write_text(json.dumps(trace.model_dump(), indent=2), encoding="utf-8")


@app.command()
def main(
    run_dir: Path = typer.Option(..., "--run-dir"),
    oracle_file: Path | None = typer.Option(None, "--oracle-file"),
) -> None:
    run_clarification(run_dir=run_dir, oracle_file=oracle_file)


if __name__ == "__main__":
    app()
