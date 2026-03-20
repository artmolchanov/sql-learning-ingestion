from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from typer.testing import CliRunner

from src.cli.run_critique import app, run_critique
from src.critique.deterministic import critique_graph_artifacts
from src.critique.repair import apply_safe_repairs
from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact
from src.models.trace import TraceArtifact
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


RUNNER = CliRunner()


def fixed_now() -> datetime:
    return datetime(2026, 3, 20, 12, 0, 0, tzinfo=timezone.utc)


def test_safe_repairs_apply_stub_assets_and_sync_refs() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0]["objective_ids"] = ["obj_missing"]
    graph_payload["skill_nodes"][0]["asset_ids"] = []
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = []

    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate(assets_payload)
    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=graph,
        assets=assets,
        core_skill_ids={"sql_select_from"},
    )

    repaired_graph, repaired_assets, repaired_critique, repair_log = apply_safe_repairs(graph, assets, critique)

    assert repaired_graph.skill_nodes[0].objective_ids == ["obj_select_from_01"]
    assert any(asset.source_origin == "repaired" for asset in repaired_assets.assets)
    assert any(entry["action"] == "create_objective_stub_asset" for entry in repair_log)
    objective_gap_issue = next(
        issue
        for issue in repaired_critique.issues
        if issue.issue_type == "asset_gap" and issue.target_object_ids == ["obj_select_from_01"]
    )
    assert objective_gap_issue.status == "needs_oracle"
    assert any(issue.status == "repaired" for issue in repaired_critique.issues if issue.issue_type == "low_confidence")


def test_ambiguous_missing_misconception_is_not_auto_repaired() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["misconceptions"] = []
    graph_payload["skill_nodes"][0]["misconception_ids"] = []
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = [assets_payload["assets"][0]]

    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=GraphArtifact.model_validate(graph_payload),
        assets=AssetsArtifact.model_validate(assets_payload),
    )
    _, _, repaired_critique, repair_log = apply_safe_repairs(
        GraphArtifact.model_validate(graph_payload),
        AssetsArtifact.model_validate(assets_payload),
        critique,
    )

    missing_mc_issue = next(issue for issue in repaired_critique.issues if issue.issue_type == "missing_misconception")
    assert missing_mc_issue.status == "needs_oracle"
    assert all(entry["action"] != "create_misconception_stub_asset" for entry in repair_log)


def test_skill_link_repair_runs_only_for_explicit_graph_integrity_issue() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0]["objective_ids"] = []
    graph_payload["skill_nodes"][0]["asset_ids"] = []
    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = critique_graph_artifacts(run_id="run_0001", graph=graph, assets=assets)

    repaired_graph, _, _, repair_log = apply_safe_repairs(graph, assets, critique)

    assert repaired_graph.skill_nodes[0].objective_ids == []
    assert repaired_graph.skill_nodes[0].asset_ids == []
    assert all(entry["action"] != "sync_skill_refs" for entry in repair_log)


def test_run_critique_cli_writes_artifacts_and_trace(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    run_dir.mkdir()
    (run_dir / "graph_draft.json").write_text(json.dumps(make_valid_graph_payload(), indent=2), encoding="utf-8")
    (run_dir / "assets_draft.json").write_text(json.dumps({"domain_id": "sql_single_table_v0", "version": "0.1.0", "assets": []}, indent=2), encoding="utf-8")
    (run_dir / "trace.json").write_text(
        json.dumps(
            {
                "run_id": "run_0001",
                "stages": [
                    {
                        "stage": "ingest",
                        "started_at": fixed_now().isoformat(),
                        "ended_at": fixed_now().isoformat(),
                        "inputs": ["source_manifest.yaml"],
                        "outputs": ["normalized_chunks.jsonl", "ingestion_run.json"],
                        "warnings": [],
                        "metrics": {"source_count": 1, "chunk_count": 1},
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    result = RUNNER.invoke(app, ["--run-dir", str(run_dir)])

    assert result.exit_code == 0, result.stdout
    assert (run_dir / "critique.json").exists()
    assert (run_dir / "repair_log.json").exists()
    assert (run_dir / "graph_draft_repaired.json").exists()
    assert (run_dir / "assets_draft_repaired.json").exists()

    trace = TraceArtifact.model_validate(json.loads((run_dir / "trace.json").read_text(encoding="utf-8")))
    assert [stage.stage for stage in trace.stages][-2:] == ["critique", "repair"]


def test_repair_log_contains_before_after_summary() -> None:
    graph = GraphArtifact.model_validate(make_valid_graph_payload())
    assets = AssetsArtifact.model_validate({"domain_id": "sql_single_table_v0", "version": "0.1.0", "assets": []})
    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=graph,
        assets=assets,
        core_skill_ids={"sql_select_from"},
    )

    _, _, _, repair_log = apply_safe_repairs(graph, assets, critique)

    assert repair_log
    assert {
        "action",
        "status",
        "issue_id",
        "rule_name",
        "reason",
        "target_object_ids",
        "changed_object_ids",
        "before",
        "after",
        "summary",
    } <= set(repair_log[0])


def test_skipped_repairs_are_logged_with_traceability_fields() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["misconceptions"] = [
        {
            "misconception_id": "mc_where_text",
            "skill_id": "sql_select_from",
            "label": "Text filter confusion",
            "description": "Learner confuses text predicates.",
            "severity": "high",
            "repair_strategy": "Explain string predicate syntax.",
        }
    ]
    graph_payload["skill_nodes"][0]["misconception_ids"] = ["mc_where_text"]
    graph_payload["learning_objectives"] = []
    graph_payload["skill_nodes"][0]["objective_ids"] = []
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = [assets_payload["assets"][0]]

    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=GraphArtifact.model_validate(graph_payload),
        assets=AssetsArtifact.model_validate(assets_payload),
    )
    _, _, repaired_critique, repair_log = apply_safe_repairs(
        GraphArtifact.model_validate(graph_payload),
        AssetsArtifact.model_validate(assets_payload),
        critique,
    )

    skipped = next(entry for entry in repair_log if entry["action"] == "create_misconception_stub_asset")
    assert skipped["status"] == "skipped"
    assert skipped["issue_id"] is not None
    assert skipped["rule_name"] == "create_misconception_remediation_stub"
    assert skipped["reason"]
    assert skipped["before"] is not None
    assert skipped["after"] is not None
    gap_issue = next(issue for issue in repaired_critique.issues if issue.issue_type == "asset_gap")
    assert gap_issue.status == "needs_oracle"
