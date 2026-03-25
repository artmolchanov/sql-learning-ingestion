from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from src.cli.validate_bundle import app, validate_bundle
from src.export.bundle import build_export_bundle
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


RUNNER = CliRunner()


def write_no_gold_configs(config_dir: Path) -> tuple[Path, Path]:
    config_dir.mkdir(parents=True, exist_ok=True)
    required_items_path = config_dir / "required_items.yaml"
    thresholds_path = config_dir / "eval_thresholds.yaml"
    required_items_path.write_text(
        "\n".join(
            [
                "domain_id: sql_single_table_v0",
                "version: 0.1.0",
                "required_objective_slots:",
                "  - slot_id: req_obj_select_from",
                "    skill_id: sql_select_from",
                "required_misconception_families:",
                "  - family_id: req_mc_select_star",
                "    skill_id: sql_select_from",
                "    label_markers:",
                "      - select star confusion",
                "required_mastery_evidence_slots:",
                "  - slot_id: req_ev_select_from",
                "    skill_id: sql_select_from",
                "    evidence_type: write_query",
            ]
        ),
        encoding="utf-8",
    )
    thresholds_path.write_text(
        "\n".join(
            [
                "structural_integrity_pass_rate_min: 1.0",
                "critical_coverage_score_min: 1.0",
                "unsupported_high_confidence_addition_rate_max: 0.0",
                "export_completeness_score_min: 1.0",
                "working_prototype_iws_min: 0.75",
                "promising_iws_min: 0.60",
                "baseline_human_touch_time_per_run: 30.0",
            ]
        ),
        encoding="utf-8",
    )
    return required_items_path, thresholds_path


def write_final_run(run_dir: Path, *, blocking_issue: bool = False) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    critique_payload = {
        "run_id": run_dir.name,
        "issues": (
            [
                {
                    "issue_id": "crit_001",
                    "issue_type": "graph_integrity",
                    "severity": "high",
                    "description": "Blocking issue remains unresolved.",
                    "target_object_ids": ["sql_select_from"],
                    "proposed_action": "manual_review",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ]
            if blocking_issue
            else []
        ),
    }
    trace_payload = {
        "run_id": run_dir.name,
        "stages": [
            {
                "stage": "ingest",
                "started_at": "2026-03-21T09:00:00Z",
                "ended_at": "2026-03-21T09:01:00Z",
                "inputs": ["source_manifest.yaml"],
                "outputs": ["normalized_chunks.jsonl"],
                "warnings": [],
                "metrics": {"chunk_count": 1},
            }
        ],
    }

    (run_dir / "graph_final.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
    (run_dir / "assets_final.json").write_text(json.dumps(assets_payload, indent=2), encoding="utf-8")
    (run_dir / "critique_final.json").write_text(json.dumps(critique_payload, indent=2), encoding="utf-8")
    (run_dir / "trace.json").write_text(json.dumps(trace_payload, indent=2), encoding="utf-8")


def test_build_export_bundle_writes_manifest_summary_and_profiles(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    write_final_run(run_dir)

    result = build_export_bundle(run_dir)

    assert result["bundle_path"] == "export_bundle.json"
    assert (run_dir / "export_bundle.json").exists()
    assert (run_dir / "export_summary.json").exists()
    assert (run_dir / "profiles.json").exists()
    assert (run_dir / "confidence_reconciliation.json").exists()

    profiles_payload = json.loads((run_dir / "profiles.json").read_text(encoding="utf-8"))
    assert profiles_payload["derived"] is True
    assert [profile["profile_id"] for profile in profiles_payload["profiles"]] == [
        "lp_beginner",
        "lp_partial_familiarity",
        "lp_refresher",
    ]


def test_bundle_valid_can_coexist_with_launchable_false(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    write_final_run(run_dir, blocking_issue=True)

    build_export_bundle(run_dir)
    checklist = validate_bundle(run_dir)

    assert checklist["bundle_valid"] is True
    assert checklist["launchable"] is False
    assert "unresolved_blocking_issues" in checklist["launch_blockers"]


def test_validate_bundle_fails_when_required_file_missing(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    write_final_run(run_dir)
    (run_dir / "trace.json").unlink()

    checklist = validate_bundle(run_dir)

    assert checklist["bundle_valid"] is False
    assert checklist["launchable"] is False
    assert any(blocker.startswith("missing_file:trace.json") for blocker in checklist["launch_blockers"])


def test_validate_bundle_cli_exits_nonzero_for_non_launchable_bundle(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    write_final_run(run_dir, blocking_issue=True)
    build_export_bundle(run_dir)

    result = RUNNER.invoke(app, ["--run-dir", str(run_dir)])

    assert result.exit_code == 1
    assert '"bundle_valid": true' in result.stdout
    assert '"launchable": false' in result.stdout


def test_validate_bundle_can_launch_when_required_items_are_covered(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    build_export_bundle(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )
    checklist = validate_bundle(
        run_dir, required_items_path=required_items_path, thresholds_path=thresholds_path
    )

    assert checklist["bundle_valid"] is True
    assert checklist["launchable"] is True
    assert checklist["gate_status"] == "pass"
    assert checklist["critical_coverage"]["score"] == 1.0


def test_validate_bundle_safe_demote_can_clear_unsupported_high_confidence_blocker(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0].pop("source_refs", None)
    graph_payload["confidence_marks"] = []
    (run_dir / "graph_final.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")

    strict_checklist = validate_bundle(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="strict_block",
    )
    safe_checklist = validate_bundle(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode="safe_demote",
    )

    assert strict_checklist["launchable"] is False
    assert "unsupported_high_confidence_additions" in strict_checklist["launch_blockers"]
    assert safe_checklist["launchable"] is True
    reconciliation = json.loads((run_dir / "confidence_reconciliation.json").read_text(encoding="utf-8"))
    assert reconciliation["mode"] == "safe_demote"
    assert reconciliation["demoted_object_ids"] == ["sql_select_from"]


def test_validate_bundle_cli_uses_exit_code_2_for_invalid_bundle(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    write_final_run(run_dir)
    (run_dir / "trace.json").unlink()

    result = RUNNER.invoke(app, ["--run-dir", str(run_dir)])

    assert result.exit_code == 2
    assert '"bundle_valid": false' in result.stdout


def test_validate_bundle_cli_accepts_reconciliation_mode(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    config_dir = tmp_path / "configs"
    required_items_path, thresholds_path = write_no_gold_configs(config_dir)
    write_final_run(run_dir)

    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0].pop("source_refs", None)
    graph_payload["confidence_marks"] = []
    (run_dir / "graph_final.json").write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")

    result = RUNNER.invoke(
        app,
        [
            "--run-dir",
            str(run_dir),
            "--required-items-path",
            str(required_items_path),
            "--thresholds-path",
            str(thresholds_path),
            "--reconciliation-mode",
            "safe_demote",
        ],
    )

    assert result.exit_code == 0
    assert '"reconciliation_mode": "safe_demote"' in result.stdout
