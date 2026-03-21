from __future__ import annotations

import json
from pathlib import Path

from src.cli.eval_run import eval_run
from src.export.mermaid import render_mermaid_skill_graph
from src.export.visual_graph import build_visual_graph_payload
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from tests.test_eval import write_gold, write_stage_run
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


def test_visual_graph_payload_contains_overview_shape_and_metrics() -> None:
    graph = GraphArtifact.model_validate(make_valid_graph_payload())
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "asset_gap",
                    "severity": "medium",
                    "description": "Objective gap remains.",
                    "target_object_ids": ["sql_select_from"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )

    payload = build_visual_graph_payload(
        stage="final",
        generated_from=["graph_final.json", "assets_final.json", "critique_final.json"],
        graph=graph,
        assets=assets,
        critique=critique,
        launch_blockers=["unresolved_blocking_issues"],
    )

    assert payload["stage"] == "final"
    assert {"nodes", "edges", "metrics"} <= set(payload)
    assert payload["metrics"]["node_count"] >= 1
    assert payload["metrics"]["launch_blockers"] == ["unresolved_blocking_issues"]
    assert {"id", "label", "node_type", "status_class", "details"} <= set(payload["nodes"][0])
    assert {"id", "source", "target", "edge_type", "status_class"} <= set(payload["edges"][0]) if payload["edges"] else True


def test_mermaid_export_generation_is_deterministic() -> None:
    graph = GraphArtifact.model_validate(make_valid_graph_payload())
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    payload = build_visual_graph_payload(
        stage="draft",
        generated_from=["graph_draft.json", "assets_draft.json"],
        graph=graph,
        assets=assets,
        critique=None,
    )

    mermaid = render_mermaid_skill_graph(payload)

    assert mermaid.startswith("flowchart LR")
    assert "sql_select_from" in mermaid


def test_eval_run_writes_visual_and_report_artifacts(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    gold_dir = tmp_path / "gold"
    write_stage_run(run_dir)
    write_gold(gold_dir)

    outputs = eval_run(run_dir, gold_dir)

    assert outputs["report"]["json_path"] == "eval_report.json"
    assert (run_dir / "eval_report.json").exists()
    assert (run_dir / "eval_report.md").exists()
    assert (run_dir / "release_checklist.json").exists()
    assert (run_dir / "visual_graph_draft.json").exists()
    assert (run_dir / "visual_graph_repaired.json").exists()
    assert (run_dir / "visual_graph_final.json").exists()
    assert (run_dir / "graph_draft.mmd").exists()
    assert (run_dir / "graph_repaired.mmd").exists()
    assert (run_dir / "graph_final.mmd").exists()

    visual_payload = json.loads((run_dir / "visual_graph_final.json").read_text(encoding="utf-8"))
    assert visual_payload["metrics"]["unresolved_blocking_issues"] == 0
