from __future__ import annotations

from src.clarify.questions import generate_clarification_questions
from src.models.assets import AssetsArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


def _graph_with_group_by_skills() -> GraphArtifact:
    payload = make_valid_graph_payload()
    payload["skill_nodes"].extend(
        [
            {
                "skill_id": "sql_aggregate_basics",
                "name": "Aggregate basics",
                "description": "Use COUNT SUM and AVG on one table.",
                "category": "procedure",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "medium",
            },
            {
                "skill_id": "sql_group_by",
                "name": "GROUP BY basics",
                "description": "Group rows by one column.",
                "category": "composition",
                "depth_level": "working",
                "status": "draft",
                "confidence": "medium",
            },
        ]
    )
    return GraphArtifact.model_validate(payload)


def test_generate_clarification_questions_is_sparse_and_actionable() -> None:
    graph = _graph_with_group_by_skills()
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = [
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
    ]
    assets = AssetsArtifact.model_validate(assets_payload)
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
                },
                {
                    "issue_id": "crit_002",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "Duplicate prerequisite ambiguity for the same pair.",
                    "target_object_ids": ["sql_group_by", "sql_aggregate_basics"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                },
                {
                    "issue_id": "crit_003",
                    "issue_type": "low_confidence",
                    "severity": "medium",
                    "description": "GROUP BY depth boundary is unclear for v0.",
                    "target_object_ids": ["sql_group_by"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                },
                {
                    "issue_id": "crit_004",
                    "issue_type": "asset_gap",
                    "severity": "medium",
                    "description": "Objective obj_select_from_01 has only weak teaching coverage and needs an example decision.",
                    "target_object_ids": ["obj_select_from_01"],
                    "proposed_action": "auto_repair",
                    "auto_repairable": True,
                    "evidence": ["objective_missing_asset"],
                    "status": "needs_oracle",
                },
                {
                    "issue_id": "crit_005",
                    "issue_type": "missing_prereq",
                    "severity": "low",
                    "description": "Low-value prerequisite question.",
                    "target_object_ids": ["sql_select_from"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                },
                {
                    "issue_id": "crit_006",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "Already resolved prerequisite should not reappear.",
                    "target_object_ids": ["sql_select_from"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "closed",
                },
            ],
        }
    )

    questions = generate_clarification_questions("run_0001", critique, graph, assets)

    assert len(questions.questions) == 3
    assert {question.question_type for question in questions.questions} == {
        "missing_prereq",
        "depth_choice",
        "missing_example",
    }
    assert all(question.blocking_level in {"blocking", "important"} for question in questions.questions)


def test_missing_example_requires_real_ambiguity_signal() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "asset_gap",
                    "severity": "medium",
                    "description": "Objective obj_select_from_01 is missing teaching coverage.",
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

    assert questions.questions == []


def test_missing_concept_is_explicitly_deferred_in_v0() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = CritiqueArtifact.model_validate(
        {
            "run_id": "run_0001",
            "issues": [
                {
                    "issue_id": "crit_001",
                    "issue_type": "missing_objective",
                    "severity": "high",
                    "description": "Skill sql_group_by has no linked learning objectives.",
                    "target_object_ids": ["sql_group_by"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )

    questions = generate_clarification_questions("run_0001", critique, graph, assets)

    assert questions.questions == []


def test_generate_clarification_questions_respects_budget() -> None:
    graph = _graph_with_group_by_skills()
    graph_payload = graph.model_dump()
    for index in range(6):
        graph_payload["skill_nodes"].append(
            {
                "skill_id": f"sql_extra_{index}",
                "name": f"Extra skill {index}",
                "description": f"Extra skill description {index}.",
                "category": "concept",
                "depth_level": "intro",
                "status": "draft",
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
                    "issue_id": f"crit_{index + 1:03d}",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": f"Question {index}",
                    "target_object_ids": [f"sql_extra_{index}", "sql_select_from"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
                for index in range(6)
            ],
        }
    )

    questions = generate_clarification_questions("run_0001", critique, graph, assets)

    assert len(questions.questions) == 5
