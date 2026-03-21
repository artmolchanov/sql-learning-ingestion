from __future__ import annotations

import json
from pathlib import Path

from src.eval.compare import compare_run_to_gold
from tests.test_export import write_final_run
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


def write_stage_run(run_dir: Path) -> None:
    write_final_run(run_dir)
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    (run_dir / "graph_draft.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (run_dir / "assets_draft.json").write_text(json.dumps(assets_payload, indent=2), encoding="utf-8")
    (run_dir / "graph_draft_repaired.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (run_dir / "assets_draft_repaired.json").write_text(json.dumps(assets_payload, indent=2), encoding="utf-8")
    (run_dir / "critique.json").write_text(json.dumps({"run_id": run_dir.name, "issues": []}, indent=2), encoding="utf-8")


def write_gold(gold_dir: Path, *, sparse: bool = False) -> None:
    gold_dir.mkdir(parents=True, exist_ok=True)
    graph_payload = make_valid_graph_payload() if not sparse else {
        "domain_id": "sql_single_table_v0",
        "version": "0.1.0",
        "final_goal": "Write basic SQL queries for simple analytical tasks on a single table",
        "skill_nodes": [],
        "prerequisite_edges": [],
        "learning_objectives": [],
        "misconceptions": [],
        "mastery_evidence": [],
        "confidence_marks": [],
    }
    assets_payload = make_valid_assets_payload() if not sparse else {
        "domain_id": "sql_single_table_v0",
        "version": "0.1.0",
        "assets": [],
    }
    (gold_dir / "graph_gold.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (gold_dir / "assets_gold.json").write_text(json.dumps(assets_payload, indent=2), encoding="utf-8")


def test_compare_run_to_gold_computes_core_metrics(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    gold_dir = tmp_path / "gold"
    write_stage_run(run_dir)
    write_gold(gold_dir)

    report = compare_run_to_gold(run_dir, gold_dir)

    final_stage = report["stages"]["final"]
    assert final_stage["available"] is True
    assert final_stage["node_metrics"]["overall"]["f1"] == 1.0
    assert final_stage["edge_metrics"]["f1"] is None
    assert final_stage["critical_objective_recall"] == 1.0
    assert final_stage["critical_misconception_recall"] == 1.0
    assert final_stage["mastery_evidence_coverage"] == 1.0


def test_compare_run_to_gold_marks_sparse_gold_as_weak(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    gold_dir = tmp_path / "gold"
    write_stage_run(run_dir)
    write_gold(gold_dir, sparse=True)

    report = compare_run_to_gold(run_dir, gold_dir)

    assert report["weak_gold"] is True
    assert report["stages"]["final"]["weak_gold"] is True
    assert report["stages"]["final"]["critical_objective_recall"] is None


def test_compare_run_to_gold_reports_improvement_flags(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    gold_dir = tmp_path / "gold"
    write_final_run(run_dir)
    empty_graph = {
        "domain_id": "sql_single_table_v0",
        "version": "0.1.0",
        "final_goal": "Write basic SQL queries for simple analytical tasks on a single table",
        "skill_nodes": [],
        "prerequisite_edges": [],
        "learning_objectives": [],
        "misconceptions": [],
        "mastery_evidence": [],
        "confidence_marks": [],
    }
    empty_assets = {"domain_id": "sql_single_table_v0", "version": "0.1.0", "assets": []}
    (run_dir / "graph_draft.json").write_text(json.dumps(empty_graph, indent=2), encoding="utf-8")
    (run_dir / "assets_draft.json").write_text(json.dumps(empty_assets, indent=2), encoding="utf-8")
    (run_dir / "graph_draft_repaired.json").write_text(json.dumps(empty_graph, indent=2), encoding="utf-8")
    (run_dir / "assets_draft_repaired.json").write_text(json.dumps(empty_assets, indent=2), encoding="utf-8")
    (run_dir / "critique.json").write_text(json.dumps({"run_id": run_dir.name, "issues": []}, indent=2), encoding="utf-8")
    write_gold(gold_dir)

    report = compare_run_to_gold(run_dir, gold_dir)

    assert report["ablation_recovery"]["improvement_detected"] is True
    assert report["ablation_recovery"]["material_improvement"] is True
