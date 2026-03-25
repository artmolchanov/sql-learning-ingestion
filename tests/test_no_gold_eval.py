from __future__ import annotations

import json
from pathlib import Path

from src.cli.eval_run import eval_run
from src.eval.no_gold_eval import evaluate_no_gold_run
from src.export.bundle import build_export_bundle
from tests.test_eval import write_gold, write_stage_run
from tests.test_export import write_final_run, write_no_gold_configs
from tests.test_models import make_valid_graph_payload


def test_evaluate_no_gold_run_reports_metric_provenance(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_stage_run(run_dir)
    build_export_bundle(run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path)

    report = evaluate_no_gold_run(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )

    assert report["evaluation_mode"] == "no_gold_primary"
    assert report["release_checklist"]["gate_status"] == "pass"
    assert report["iws"]["iws_mode"] == "renormalized"
    assert report["metrics"]["primary_leaf_metrics"]["OperationalLeverageScore"]["status"] == "unavailable"
    assert report["metrics"]["supporting_leaf_metrics"]["CritiqueAcceptedIssuePrecision"]["status"] == "unavailable"
    assert report["metrics"]["supporting_leaf_metrics"]["RerunStability"]["status"] == "unavailable"


def test_required_misconception_family_reports_matched_marker(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    report = evaluate_no_gold_run(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )

    family = report["metrics"]["critical_coverage"]["details"]["required_misconception_families"][0]
    assert family["covered"] is True
    assert family["matched_marker"] == "select_star_confusion"


def test_unsupported_high_confidence_addition_detection_is_measurable(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0].pop("source_refs", None)
    graph_payload["confidence_marks"] = []
    (run_dir / "graph_final.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (run_dir / "graph_draft.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (run_dir / "graph_draft_repaired.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")

    report = evaluate_no_gold_run(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )

    metric = report["metrics"]["supporting_leaf_metrics"]["UnsupportedHighConfidenceAdditionRate"]
    assert metric["status"] == "measured"
    assert metric["value"] == 1.0
    assert metric["numerator"] == 1


def test_safe_demote_reconciliation_removes_unsupported_high_confidence_blocker(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0].pop("source_refs", None)
    graph_payload["confidence_marks"] = []
    (run_dir / "graph_final.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    build_export_bundle(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="safe_demote",
    )

    strict_report = evaluate_no_gold_run(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="strict_block",
    )
    safe_report = evaluate_no_gold_run(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="safe_demote",
    )

    assert strict_report["release_checklist"]["launchable"] is False
    assert "unsupported_high_confidence_additions" in strict_report["release_checklist"]["launch_blockers"]
    assert (
        safe_report["metrics"]["supporting_leaf_metrics"]["UnsupportedHighConfidenceAdditionRate"]["value"] == 0.0
    )
    assert safe_report["metrics"]["confidence_reconciliation"]["demoted_object_ids"] == ["sql_select_from"]
    assert safe_report["release_checklist"]["launchable"] is True


def test_eval_run_without_gold_writes_primary_report_only(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_stage_run(run_dir)

    outputs = eval_run(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )
    report = json.loads((run_dir / outputs["report"]["json_path"]).read_text(encoding="utf-8"))

    assert report["evaluation_mode"] == "no_gold_primary"
    assert report["reference_eval"] is None
    assert report["primary_eval"]["release_checklist"]["launchable"] is True


def test_eval_run_with_gold_keeps_reference_eval_secondary(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    gold_dir = tmp_path / "gold"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_stage_run(run_dir)
    write_gold(gold_dir)

    eval_run(
        run_dir,
        gold_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
    )
    report = json.loads((run_dir / "eval_report.json").read_text(encoding="utf-8"))

    assert report["primary_eval"]["release_checklist"]["launchable"] is True
    assert report["reference_eval"] is not None
    assert report["reference_eval"]["stages"]["final"]["available"] is True


def test_eval_run_writes_confidence_reconciliation_artifact(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_stage_run(run_dir)

    outputs = eval_run(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="safe_demote",
    )

    assert (run_dir / "confidence_reconciliation.json").exists()
    assert outputs["release_checklist"] == "release_checklist.json"
