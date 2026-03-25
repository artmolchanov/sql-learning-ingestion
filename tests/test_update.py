from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src.clarify.oracle import load_oracle_answers
from src.clarify.questions import generate_clarification_questions
from src.cli.run_clarification import app, run_clarification
from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from src.models.trace import TraceArtifact
from src.update.confidence import apply_oracle_confidence_mark
from src.update.patcher import apply_oracle_answers
from tests.test_clarification import _graph_with_group_by_skills
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


RUNNER = CliRunner()


def fixed_now() -> datetime:
    return datetime(2026, 3, 21, 9, 0, 0, tzinfo=timezone.utc)


def test_apply_oracle_confidence_mark_requires_deterministic_acceptance() -> None:
    graph_payload = make_valid_graph_payload()

    with pytest.raises(ValueError, match="deterministically accepted"):
        apply_oracle_confidence_mark(graph_payload, "sql_select_from", confidence="high")


def test_load_oracle_answers_rejects_unknown_question(tmp_path: Path) -> None:
    questions = ClarificationArtifact.model_validate(
        {
            "run_id": "run_0001",
            "questions": [
                {
                    "question_id": "cq_depth_sql_group_by",
                    "issue_id": "crit_001",
                    "question_text": "Choose a depth.",
                    "question_type": "depth_choice",
                    "why_needed": "Need depth.",
                    "blocking_level": "important",
                    "target_object_ids": ["sql_group_by"],
                }
            ],
        }
    )
    oracle_file = tmp_path / "oracle.yaml"
    oracle_file.write_text(
        "run_id: run_0001\nanswers:\n  - question_id: cq_missing\n    answer: intro\n    updates:\n      depth_level: intro\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unknown question_id"):
        load_oracle_answers(oracle_file, questions)


def test_load_oracle_answers_rejects_malformed_updates(tmp_path: Path) -> None:
    questions = ClarificationArtifact.model_validate(
        {
            "run_id": "run_0001",
            "questions": [
                {
                    "question_id": "cq_depth_sql_group_by",
                    "issue_id": "crit_001",
                    "question_text": "Choose a depth.",
                    "question_type": "depth_choice",
                    "why_needed": "Need depth.",
                    "blocking_level": "important",
                    "target_object_ids": ["sql_group_by"],
                }
            ],
        }
    )
    oracle_file = tmp_path / "oracle.yaml"
    oracle_file.write_text(
        "run_id: run_0001\nanswers:\n  - question_id: cq_depth_sql_group_by\n    answer: intro\n    updates: {}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="requires updates.depth_level"):
        load_oracle_answers(oracle_file, questions)


def test_load_oracle_answers_rejects_updates_outside_question_scope(tmp_path: Path) -> None:
    questions = ClarificationArtifact.model_validate(
        {
            "run_id": "run_0001",
            "questions": [
                {
                    "question_id": "cq_prereq_sql_group_by_sql_aggregate_basics",
                    "issue_id": "crit_001",
                    "question_text": "Clarify the prerequisite.",
                    "question_type": "missing_prereq",
                    "why_needed": "Need prerequisite direction.",
                    "blocking_level": "blocking",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                }
            ],
        }
    )
    oracle_file = tmp_path / "oracle.yaml"
    oracle_file.write_text(
        "\n".join(
            [
                "run_id: run_0001",
                "answers:",
                "  - question_id: cq_prereq_sql_group_by_sql_aggregate_basics",
                "    answer: Add an unrelated prerequisite.",
                "    updates:",
                "      action: ensure",
                "      from_skill_id: sql_select_from",
                "      to_skill_id: sql_group_by",
                "      relation_type: hard_prereq",
                "      rationale: Unrelated skill should come first.",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="outside its scope"):
        load_oracle_answers(oracle_file, questions)


def test_apply_oracle_answers_updates_only_targeted_objects() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "GROUP BY should depend on aggregate basics.",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )
    questions = generate_clarification_questions("run_0001", critique, graph, assets)
    oracle_file = Path("oracle.json")
    answers = {
        "run_id": "run_0001",
        "answers": [
            {
                "question_id": questions.questions[0].question_id,
                "answer": "Add a hard prerequisite from aggregates to GROUP BY.",
                "updates": {
                    "action": "ensure",
                    "from_skill_id": "sql_aggregate_basics",
                    "to_skill_id": "sql_group_by",
                    "relation_type": "hard_prereq",
                    "rationale": "Aggregate concepts should come first.",
                },
            }
        ],
    }
    oracle_artifact = load_oracle_answers_payload(answers, questions)

    final_graph, final_assets, final_critique, patch_log = apply_oracle_answers(
        graph, assets, critique, questions, oracle_artifact
    )

    assert any(
        edge.from_skill_id == "sql_aggregate_basics" and edge.to_skill_id == "sql_group_by"
        for edge in final_graph.prerequisite_edges
    )
    assert final_critique.issues[0].status == "closed"
    assert final_critique.issues[0].linked_question_id == questions.questions[0].question_id
    assert any(
        mark.object_id.startswith("edge_") and "oracle_confirmed" in mark.reason_codes
        for mark in final_graph.confidence_marks
    )
    assert final_assets.model_dump() == assets.model_dump()
    assert patch_log[0]["changed_object_ids"]
    untouched_skill = next(skill for skill in final_graph.skill_nodes if skill.skill_id == "sql_select_from")
    assert untouched_skill.model_dump() == next(
        skill.model_dump() for skill in graph.skill_nodes if skill.skill_id == "sql_select_from"
    )


def test_noop_prerequisite_removal_does_not_close_issue() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "graph_integrity",
                    "severity": "high",
                    "description": "Resolve the prerequisite conflict around GROUP BY.",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )
    questions = ClarificationArtifact.model_validate(
        {
            "run_id": "run_0001",
            "questions": [
                {
                    "question_id": "cq_conflict_sql_group_by_sql_aggregate_basics",
                    "issue_id": "crit_001",
                    "question_text": "Resolve the prerequisite conflict.",
                    "question_type": "conflict_resolution",
                    "why_needed": "Need explicit structural decision.",
                    "blocking_level": "blocking",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                }
            ],
        }
    )
    oracle_artifact = load_oracle_answers_payload(
        {
            "run_id": "run_0001",
            "answers": [
                {
                    "question_id": "cq_conflict_sql_group_by_sql_aggregate_basics",
                    "answer": "Remove the edge.",
                    "updates": {
                        "action": "remove",
                        "from_skill_id": "sql_aggregate_basics",
                        "to_skill_id": "sql_group_by",
                    },
                }
            ],
        },
        questions,
    )

    final_graph, _, final_critique, patch_log = apply_oracle_answers(
        graph, assets, critique, questions, oracle_artifact
    )

    assert final_graph.prerequisite_edges == []
    assert final_critique.issues[0].status == "needs_oracle"
    assert patch_log[0]["verification"]["integrity_issues"] == ["no_effective_change"]


def test_post_update_integrity_blocks_clean_closure_on_cycle() -> None:
    graph_payload = _graph_with_group_by_skills().model_dump()
    graph_payload["prerequisite_edges"].append(
        {
            "edge_id": "edge_group_by_to_aggregate",
            "from_skill_id": "sql_group_by",
            "to_skill_id": "sql_aggregate_basics",
            "relation_type": "hard_prereq",
            "rationale": "Seeded reverse edge for cycle test.",
            "confidence": "medium",
        }
    )
    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "GROUP BY should depend on aggregate basics.",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )
    questions = generate_clarification_questions("run_0001", critique, graph, assets)
    oracle_artifact = load_oracle_answers_payload(
        {
            "run_id": "run_0001",
            "answers": [
                {
                    "question_id": questions.questions[0].question_id,
                    "answer": "Add the reverse prerequisite too.",
                    "updates": {
                        "action": "ensure",
                        "from_skill_id": "sql_aggregate_basics",
                        "to_skill_id": "sql_group_by",
                        "relation_type": "hard_prereq",
                        "rationale": "Create the opposite dependency.",
                    },
                }
            ],
        },
        questions,
    )

    final_graph, _, final_critique, patch_log = apply_oracle_answers(
        graph, assets, critique, questions, oracle_artifact
    )

    assert any(
        edge.from_skill_id == "sql_aggregate_basics" and edge.to_skill_id == "sql_group_by"
        for edge in final_graph.prerequisite_edges
    )
    assert final_critique.issues[0].status == "needs_oracle"
    assert any(issue["code"] == "prerequisite_cycle" for issue in patch_log[0]["verification"]["integrity_issues"])


def test_apply_oracle_answers_can_add_example_asset_and_close_issue() -> None:
    graph = GraphArtifact.model_validate(make_valid_graph_payload())
    assets = AssetsArtifact.model_validate(
        {
            "domain_id": "sql_single_table_v0",
            "version": "0.1.0",
            "assets": [
                {
                    "asset_id": "asset_stub_obj_select_from_01",
                    "asset_type": "explanation",
                    "title": "Stub explanation for obj_select_from_01",
                    "skill_ids": ["sql_select_from"],
                    "objective_ids": ["obj_select_from_01"],
                    "body": "Stub explanation asset created during repair.",
                    "source_origin": "repaired",
                    "status": "draft",
                    "confidence": "low",
                }
            ],
        }
    )
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_010",
                    "issue_type": "asset_gap",
                    "severity": "medium",
                    "description": "Objective obj_select_from_01 needs an explicit example decision.",
                    "target_object_ids": ["obj_select_from_01"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "evidence": ["objective_missing_asset"],
                    "status": "needs_oracle",
                }
            ],
        }
    )
    questions = generate_clarification_questions("run_0001", critique, graph, assets)
    question = next(question for question in questions.questions if question.question_type == "missing_example")
    oracle_artifact = load_oracle_answers_payload(
        {
            "run_id": "run_0001",
            "answers": [
                {
                    "question_id": question.question_id,
                    "answer": "A worked example is required.",
                    "updates": {
                        "example_required": True,
                        "asset": {
                            "title": "SELECT FROM example",
                            "body": "Example: SELECT name FROM employees;",
                        },
                    },
                }
            ],
        },
        questions,
    )

    _, final_assets, final_critique, patch_log = apply_oracle_answers(
        graph, assets, critique, questions, oracle_artifact
    )

    assert any(asset.asset_type == "worked_example" for asset in final_assets.assets)
    assert final_critique.issues[0].status == "closed"
    assert patch_log[0]["action"] == "apply_example_requirement_update"


def test_run_clarification_cli_writes_questions_updates_and_trace(tmp_path: Path) -> None:
    run_dir = tmp_path / "run_0001"
    run_dir.mkdir()
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "GROUP BY should depend on aggregate basics.",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )
    (run_dir / "graph_draft_repaired.json").write_text(json.dumps(graph.model_dump(), indent=2), encoding="utf-8")
    (run_dir / "assets_draft_repaired.json").write_text(json.dumps(assets.model_dump(), indent=2), encoding="utf-8")
    (run_dir / "critique.json").write_text(json.dumps(critique.model_dump(), indent=2), encoding="utf-8")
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
                        "outputs": ["normalized_chunks.jsonl"],
                        "warnings": [],
                        "metrics": {"chunk_count": 1},
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    questions = generate_clarification_questions("run_0001", critique, graph, assets)
    oracle_path = run_dir / "oracle.yaml"
    oracle_path.write_text(
        "\n".join(
            [
                "run_id: run_0001",
                "answers:",
                f"  - question_id: {questions.questions[0].question_id}",
                "    answer: Add a hard prerequisite from aggregates to GROUP BY.",
                "    updates:",
                "      action: ensure",
                "      from_skill_id: sql_aggregate_basics",
                "      to_skill_id: sql_group_by",
                "      relation_type: hard_prereq",
                "      rationale: Aggregate concepts should come first.",
            ]
        ),
        encoding="utf-8",
    )

    result = RUNNER.invoke(app, ["--run-dir", str(run_dir), "--oracle-file", str(oracle_path)])

    assert result.exit_code == 0, result.stdout
    assert (run_dir / "clarification_questions.json").exists()
    assert (run_dir / "oracle_answers_applied.json").exists()
    assert (run_dir / "graph_final.json").exists()
    assert (run_dir / "assets_final.json").exists()
    assert (run_dir / "critique_final.json").exists()

    trace = TraceArtifact.model_validate(json.loads((run_dir / "trace.json").read_text(encoding="utf-8")))
    assert [stage.stage for stage in trace.stages][-2:] == ["clarification", "update"]


def load_oracle_answers_payload(payload: dict, questions: ClarificationArtifact):
    temp_path = Path.cwd() / ".tmp_oracle_answers.json"
    temp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    try:
        return load_oracle_answers(temp_path, questions)
    finally:
        temp_path.unlink(missing_ok=True)
