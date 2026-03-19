from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.graph.ids import ensure_prefixed_id, make_stable_id, normalize_id_fragment
from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact
from src.models.common import validate_with_json_schema
from src.models.critique import CritiqueArtifact
from src.models.export import ExportArtifact
from src.models.graph import GraphArtifact
from src.models.trace import IngestionRun, TraceArtifact


def make_valid_graph_payload() -> dict:
    return {
        "domain_id": "sql_single_table_v0",
        "version": "0.1.0",
        "final_goal": "Write basic SQL queries for simple analytical tasks on a single table",
        "skill_nodes": [
            {
                "skill_id": "sql_select_from",
                "name": "SELECT FROM basics",
                "description": "Read columns from one table.",
                "category": "procedure",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "high",
                "objective_ids": ["obj_select_from_01"],
                "asset_ids": ["asset_expl_select_from_01"],
                "misconception_ids": ["mc_select_star_means_all_rows"],
            }
        ],
        "prerequisite_edges": [],
        "learning_objectives": [
            {
                "objective_id": "obj_select_from_01",
                "skill_id": "sql_select_from",
                "statement": "Write a basic SELECT FROM query.",
                "cognitive_level": "apply",
                "evidence_ids": ["ev_select_from_write"],
            }
        ],
        "misconceptions": [
            {
                "misconception_id": "mc_select_star_means_all_rows",
                "skill_id": "sql_select_from",
                "label": "SELECT star confusion",
                "description": "Learner thinks star returns all rows.",
                "severity": "high",
                "repair_strategy": "Explain that * selects columns.",
                "confidence": "medium",
            }
        ],
        "mastery_evidence": [
            {
                "evidence_id": "ev_select_from_write",
                "skill_id": "sql_select_from",
                "evidence_type": "write_query",
                "rubric": "Query includes SELECT and FROM.",
                "pass_criteria": "Uses the requested columns.",
                "objective_ids": ["obj_select_from_01"],
            }
        ],
        "confidence_marks": [
            {
                "object_type": "SkillNode",
                "object_id": "sql_select_from",
                "confidence": "high",
                "reason_codes": ["direct_source_support"],
            }
        ],
    }


def make_valid_assets_payload() -> dict:
    return {
        "domain_id": "sql_single_table_v0",
        "version": "0.1.0",
        "assets": [
            {
                "asset_id": "asset_expl_select_from_01",
                "asset_type": "explanation",
                "title": "SELECT FROM walkthrough",
                "skill_ids": ["sql_select_from"],
                "objective_ids": ["obj_select_from_01"],
                "body": "Use SELECT to choose columns and FROM to name the table.",
                "source_origin": "authored",
                "status": "draft",
            },
            {
                "asset_id": "asset_rem_select_from_01",
                "asset_type": "remediation_snippet",
                "title": "SELECT star remediation",
                "skill_ids": ["sql_select_from"],
                "objective_ids": ["obj_select_from_01"],
                "misconception_ids": ["mc_select_star_means_all_rows"],
                "body": "The star selects all columns, not all rows.",
                "source_origin": "generated",
                "status": "draft",
            },
        ],
    }


def test_graph_artifact_validates_with_pydantic_and_schema() -> None:
    artifact = GraphArtifact.model_validate_and_schema(make_valid_graph_payload())
    assert artifact.skill_nodes[0].skill_id == "sql_select_from"
    validate_with_json_schema(artifact.model_dump(), "graph.schema.json")


def test_graph_artifact_forbids_extra_fields() -> None:
    payload = make_valid_graph_payload()
    payload["unexpected"] = True
    with pytest.raises(ValidationError):
        GraphArtifact.model_validate(payload)


def test_graph_artifact_rejects_invalid_enum_value() -> None:
    payload = make_valid_graph_payload()
    payload["skill_nodes"][0]["category"] = "strategy"
    with pytest.raises(ValidationError):
        GraphArtifact.model_validate(payload)


def test_graph_artifact_schema_rejects_empty_objective_evidence_list() -> None:
    payload = make_valid_graph_payload()
    payload["learning_objectives"][0]["evidence_ids"] = []
    with pytest.raises(ValidationError):
        GraphArtifact.model_validate_and_schema(payload)


def test_assets_artifact_validates_with_schema() -> None:
    artifact = AssetsArtifact.model_validate_and_schema(make_valid_assets_payload())
    assert len(artifact.assets) == 2
    validate_with_json_schema(artifact.model_dump(), "assets.schema.json")


def test_assets_artifact_rejects_bad_asset_id_pattern() -> None:
    payload = make_valid_assets_payload()
    payload["assets"][0]["asset_id"] = "bad_id"
    with pytest.raises(ValidationError):
        AssetsArtifact.model_validate(payload)


def test_critique_artifact_rejects_empty_target_ids() -> None:
    payload = {
        "run_id": "run_0001",
        "issues": [
            {
                "issue_id": "crit_001",
                "issue_type": "graph_integrity",
                "severity": "high",
                "description": "Broken reference",
                "target_object_ids": [],
                "proposed_action": "manual_review",
                "auto_repairable": False,
            }
        ],
    }
    with pytest.raises(ValidationError):
        CritiqueArtifact.model_validate(payload)


def test_clarification_artifact_enforces_question_budget() -> None:
    payload = {
        "run_id": "run_0001",
        "questions": [
            {
                "question_id": f"cq_q_{index}",
                "issue_id": "crit_001",
                "question_text": "Clarify missing item?",
                "question_type": "missing_concept",
                "why_needed": "Need to resolve ambiguity.",
                "blocking_level": "important",
            }
            for index in range(6)
        ],
    }
    with pytest.raises(ValidationError):
        ClarificationArtifact.model_validate(payload)


def test_trace_artifact_accepts_datetime_payload() -> None:
    artifact = TraceArtifact.model_validate_and_schema(
        {
            "run_id": "run_0001",
            "stages": [
                {
                    "stage": "graph_build",
                    "started_at": "2026-03-20T09:00:00Z",
                    "ended_at": "2026-03-20T09:01:00Z",
                    "inputs": ["candidate_objects.json"],
                    "outputs": ["graph_draft.json"],
                }
            ],
        }
    )
    assert artifact.stages[0].stage == "graph_build"
    validate_with_json_schema(artifact.model_dump(), "trace.schema.json")


def test_ingestion_run_validates_schema() -> None:
    artifact = IngestionRun.model_validate_and_schema(
        {
            "run_id": "run_0001",
            "domain_id": "sql_single_table_v0",
            "source_pack_id": "raw_pack_v0",
            "model_config": {"main_model": "gpt-5.4"},
            "started_at": "2026-03-20T09:00:00Z",
            "ended_at": "2026-03-20T09:03:00Z",
            "input_manifest": ["data/raw/source_manifest.yaml"],
            "output_manifest": ["graph_draft.json"],
            "status": "completed",
        }
    )
    assert artifact.status == "completed"
    assert "model_config" in artifact.model_dump()
    assert "model_settings" not in artifact.model_dump()
    assert artifact.model_dump()["model_config"] == {"main_model": "gpt-5.4"}


def test_export_artifact_validates_summary_bounds() -> None:
    artifact = ExportArtifact.model_validate_and_schema(
        {
            "export_id": "export_0001",
            "domain_id": "sql_single_table_v0",
            "graph_file": "graph_final.json",
            "asset_file": "assets_final.json",
            "profiles_file": "profiles.json",
            "issues_file": "critique_final.json",
            "trace_file": "trace.json",
            "summary": {
                "skill_count": 3,
                "edge_count": 2,
                "core_skill_asset_coverage": 1.0,
                "open_blocking_issues": 0,
            },
        }
    )
    assert artifact.summary.skill_count == 3


def test_normal_model_dump_omits_none_and_uses_schema_keys() -> None:
    artifact = GraphArtifact.model_validate(make_valid_graph_payload())
    dumped = artifact.model_dump()
    assert "aliases" not in dumped["skill_nodes"][0]
    validate_with_json_schema(dumped, "graph.schema.json")


def test_id_normalization_is_deterministic() -> None:
    assert normalize_id_fragment("GROUP BY Basics!") == "group_by_basics"
    assert ensure_prefixed_id("sql", "WHERE clause") == "sql_where_clause"
    assert make_stable_id("obj", "WHERE clause", {"obj_where_clause"}) == "obj_where_clause_02"
