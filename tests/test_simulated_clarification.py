from __future__ import annotations

from pathlib import Path

import pytest

from src.cli.run_simulated_clarification import _run_persona_trace
from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact
from src.models.critique import CritiqueArtifact
from src.sim.answer_interpreter import interpret_answer, validate_interpreted_proposal
from src.sim.openai_client import OpenAIClientError, OpenAITextClient
from src.sim.personas import get_persona
from src.sim.simulated_sme import simulate_sme_answer
from tests.test_clarification import _graph_with_group_by_skills
from tests.test_models import make_valid_assets_payload


class FakeClient:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)

    def generate_text(self, **_: object) -> str:
        if not self._responses:
            raise AssertionError("No fake responses left.")
        return self._responses.pop(0)


def _question() -> ClarificationArtifact:
    return ClarificationArtifact.model_validate(
        {
            "run_id": "run_demo_ablation_0002",
            "questions": [
                {
                    "question_id": "cq_missing_prereq_sql_order_by_sql_limit",
                    "issue_id": "crit_010",
                    "question_text": "Should skill 'order by', skill 'limit' have an explicit prerequisite relation in v0? If yes, confirm the direction and strength.",
                    "question_type": "missing_prereq",
                    "why_needed": "The current graph lacks a confirmed prerequisite decision for a blocking dependency.",
                    "blocking_level": "blocking",
                    "suggested_answers": [
                        "Add a hard prerequisite",
                        "Add a soft prerequisite",
                        "No prerequisite is needed",
                    ],
                    "target_object_ids": ["sql_order_by", "sql_limit"],
                }
            ],
        }
    )


def _critique() -> CritiqueArtifact:
    return CritiqueArtifact.model_validate(
        {
            "run_id": "run_demo_ablation_0002",
            "issues": [
                {
                    "issue_id": "crit_010",
                    "issue_type": "missing_prereq",
                    "severity": "high",
                    "description": "LIMIT should depend on ORDER BY when stable ordering matters.",
                    "target_object_ids": ["sql_order_by", "sql_limit"],
                    "proposed_action": "ask_oracle",
                    "auto_repairable": False,
                    "status": "needs_oracle",
                }
            ],
        }
    )


def test_missing_api_key_fails_clearly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("", encoding="utf-8")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL_SIM_DEFAULT", raising=False)

    with pytest.raises(OpenAIClientError, match="OPENAI_API_KEY is missing"):
        OpenAITextClient.from_env(env_path=env_path)


def test_persona_selection_works() -> None:
    assert get_persona("clear_sme").name == "clear_sme"
    with pytest.raises(ValueError, match="Unknown simulated persona"):
        get_persona("missing_persona")


def test_simulated_sme_returns_bounded_raw_text() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    question = _question().questions[0]
    issue = _critique().issues[0]
    result = simulate_sme_answer(
        question=question,
        issue=issue,
        graph=graph,
        assets=assets,
        persona_name="clear_sme",
        client=FakeClient(["ORDER BY should come before LIMIT in v0. Make it a hard prerequisite."]),
    )

    assert result["persona"] == "clear_sme"
    assert "ORDER BY should come before LIMIT" in result["raw_sme_answer"]


def test_interpreter_produces_structured_candidate_proposal() -> None:
    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    question = _question().questions[0]
    issue = _critique().issues[0]
    client = FakeClient(
        [
            """
            {
              "specific_enough": true,
              "follow_up_needed": false,
              "follow_up_reason": null,
              "ambiguity_remaining": false,
              "confidence": "high",
              "notes": "The answer names one explicit prerequisite relation.",
              "candidate_answer": {
                "question_id": "cq_missing_prereq_sql_order_by_sql_limit",
                "answer": "ORDER BY should come before LIMIT as a hard prerequisite.",
                "updates": {
                  "action": "ensure",
                  "from_skill_id": "sql_order_by",
                  "to_skill_id": "sql_limit",
                  "relation_type": "hard_prereq",
                  "rationale": "Stable ordering should come first."
                },
                "target_object_ids": ["sql_order_by", "sql_limit"]
              }
            }
            """
        ]
    )

    proposal = interpret_answer(
        question=question,
        issue=issue,
        raw_answer="ORDER BY should come before LIMIT as a hard prerequisite.",
        graph=graph,
        assets=assets,
        client=client,
    )

    assert proposal["specific_enough"] is True
    assert proposal["candidate_answer"]["updates"]["to_skill_id"] == "sql_limit"


def test_out_of_scope_interpreted_updates_are_rejected() -> None:
    questions = _question()
    proposal = {
        "candidate_answer": {
            "question_id": "cq_missing_prereq_sql_order_by_sql_limit",
            "answer": "Add an unrelated prerequisite.",
            "updates": {
                "action": "ensure",
                "from_skill_id": "sql_select_from",
                "to_skill_id": "sql_limit",
                "relation_type": "hard_prereq",
                "rationale": "Out of scope.",
            },
            "target_object_ids": ["sql_select_from", "sql_limit"],
        }
    }

    validation = validate_interpreted_proposal(
        proposal=proposal,
        question=questions.questions[0],
        questions_artifact=questions,
    )

    assert validation["accepted"] is False
    assert validation["oracle_confirmed_allowed"] is False
    assert "exceed question scope" in validation["reason"]


def test_follow_up_cap_is_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.cli.run_simulated_clarification as sim_cli

    graph = _graph_with_group_by_skills()
    assets = AssetsArtifact.model_validate(make_valid_assets_payload())
    critique = _critique()
    questions = _question()

    responses = iter(
        [
            {"persona": "uncertain_sme", "system_question": questions.questions[0].question_text, "raw_sme_answer": "Depends."},
            {"persona": "uncertain_sme", "system_question": "follow_up", "raw_sme_answer": "Still depends."},
        ]
    )
    proposals = iter(
        [
            {
                "specific_enough": False,
                "follow_up_needed": True,
                "follow_up_reason": "Need one explicit choice.",
                "ambiguity_remaining": True,
                "confidence": "low",
                "notes": "Too vague.",
                "candidate_answer": None,
            },
            {
                "specific_enough": False,
                "follow_up_needed": True,
                "follow_up_reason": "Still vague.",
                "ambiguity_remaining": True,
                "confidence": "low",
                "notes": "Still too vague.",
                "candidate_answer": None,
            },
        ]
    )

    monkeypatch.setattr(sim_cli, "simulate_sme_answer", lambda **_: next(responses))
    monkeypatch.setattr(sim_cli, "interpret_answer", lambda **_: next(proposals))

    result = _run_persona_trace(
        persona_name="uncertain_sme",
        question=questions.questions[0],
        issue=critique.issues[0],
        graph=graph,
        assets=assets,
        critique=critique,
        one_question_artifact=questions,
        client=FakeClient([]),
        max_followups=1,
    )

    assert result["follow_up_count"] == 1
    assert result["applied_update"] is False
    assert result["oracle_confirmed_allowed"] is False
