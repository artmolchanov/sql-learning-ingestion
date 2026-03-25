from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from src.models.clarify import ClarificationArtifact, ClarificationQuestion
from src.models.common import StrictModel
from src.models.enums import QuestionType


class OracleAnswerEntry(StrictModel):
    question_id: str
    answer: str
    updates: dict[str, Any] | None = None
    target_object_ids: list[str] | None = None


class OracleAnswerArtifact(StrictModel):
    run_id: str | None = None
    answers: list[OracleAnswerEntry]


def load_oracle_answers(
    oracle_file: str | Path, questions: ClarificationArtifact, expected_run_id: str | None = None
) -> OracleAnswerArtifact:
    path = Path(oracle_file)
    if not path.exists():
        raise FileNotFoundError(f"Oracle answer file does not exist: {path}")

    payload = _load_payload(path)
    answers = OracleAnswerArtifact.model_validate(payload)
    _validate_answers_against_questions(answers, questions, expected_run_id or questions.run_id)
    return answers


def load_oracle_answers_payload(
    payload: dict[str, Any], questions: ClarificationArtifact, expected_run_id: str | None = None
) -> OracleAnswerArtifact:
    answers = OracleAnswerArtifact.model_validate(payload)
    _validate_answers_against_questions(answers, questions, expected_run_id or questions.run_id)
    return answers


def _load_payload(path: Path) -> dict[str, Any]:
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    if path.suffix.lower() in {".yaml", ".yml"}:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("Oracle answer file must contain a top-level mapping.")
        return loaded
    raise ValueError(f"Unsupported oracle answer file type: {path.suffix}")


def _validate_answers_against_questions(
    answers: OracleAnswerArtifact, questions: ClarificationArtifact, expected_run_id: str
) -> None:
    if answers.run_id is not None and answers.run_id != expected_run_id:
        raise ValueError(f"Oracle run_id {answers.run_id!r} does not match expected run_id {expected_run_id!r}.")

    questions_by_id = {question.question_id: question for question in questions.questions}
    seen_question_ids: set[str] = set()
    for answer in answers.answers:
        if answer.question_id not in questions_by_id:
            raise ValueError(f"Oracle answer references unknown question_id {answer.question_id!r}.")
        if answer.question_id in seen_question_ids:
            raise ValueError(f"Oracle answer file contains duplicate answers for {answer.question_id!r}.")
        seen_question_ids.add(answer.question_id)
        _validate_answer_payload(answer, questions_by_id[answer.question_id])


def _validate_answer_payload(answer: OracleAnswerEntry, question: ClarificationQuestion) -> None:
    updates = answer.updates or {}
    _validate_answer_target_scope(answer, question)
    if question.question_type == QuestionType.DEPTH_CHOICE.value:
        depth_level = updates.get("depth_level")
        if depth_level not in {"intro", "working", "reinforcement"}:
            raise ValueError(f"Question {question.question_id} requires updates.depth_level.")
        return

    if question.question_type in {QuestionType.MISSING_PREREQ.value, QuestionType.CONFLICT_RESOLUTION.value}:
        action = updates.get("action", "ensure")
        if action not in {"ensure", "remove"}:
            raise ValueError(f"Question {question.question_id} requires updates.action of 'ensure' or 'remove'.")
        _validate_prerequisite_scope(question, updates)
        if action == "remove":
            if not updates.get("edge_id") and not (
                updates.get("from_skill_id") and updates.get("to_skill_id")
            ):
                raise ValueError(
                    f"Question {question.question_id} remove action requires edge_id or from/to skill ids."
                )
            return
        required = {"from_skill_id", "to_skill_id", "relation_type", "rationale"}
        missing = sorted(required - set(updates))
        if missing:
            raise ValueError(
                f"Question {question.question_id} is missing prerequisite update fields: {', '.join(missing)}."
            )
        return

    if question.question_type == QuestionType.MISSING_EXAMPLE.value:
        if "example_required" not in updates or not isinstance(updates["example_required"], bool):
            raise ValueError(f"Question {question.question_id} requires boolean updates.example_required.")
        _validate_example_scope(question, updates)
        if updates["example_required"]:
            asset_payload = updates.get("asset")
            if not isinstance(asset_payload, dict):
                raise ValueError(
                    f"Question {question.question_id} requires updates.asset when example_required is true."
                )
            missing = sorted({"title", "body"} - set(asset_payload))
            if missing:
                raise ValueError(
                    f"Question {question.question_id} asset payload is missing fields: {', '.join(missing)}."
                )
        return

    if question.question_type == QuestionType.MISCONCEPTION_CHECK.value:
        severity = updates.get("severity")
        misconception_id = updates.get("misconception_id") or _first_matching_target(
            question, prefix="mc_"
        )
        if severity not in {"low", "medium", "high"} or misconception_id is None:
            raise ValueError(
                f"Question {question.question_id} requires misconception_id and severity for misconception updates."
            )
        _validate_misconception_scope(question, misconception_id)
        return


def _validate_answer_target_scope(answer: OracleAnswerEntry, question: ClarificationQuestion) -> None:
    question_targets = set(question.target_object_ids or [])
    answer_targets = set(answer.target_object_ids or [])
    if answer_targets and not answer_targets.issubset(question_targets):
        raise ValueError(
            f"Question {question.question_id} answer targets {sorted(answer_targets)} exceed question scope {sorted(question_targets)}."
        )


def _validate_prerequisite_scope(question: ClarificationQuestion, updates: dict[str, Any]) -> None:
    question_targets = set(question.target_object_ids or [])
    skill_targets = {object_id for object_id in question_targets if object_id.startswith("sql_")}
    edge_targets = {object_id for object_id in question_targets if object_id.startswith("edge_")}
    from_skill_id = updates.get("from_skill_id")
    to_skill_id = updates.get("to_skill_id")
    edge_id = updates.get("edge_id")

    if edge_id is not None and edge_id not in edge_targets:
        raise ValueError(f"Question {question.question_id} cannot modify edge {edge_id!r} outside its scope.")
    for skill_id in [from_skill_id, to_skill_id]:
        if skill_id is not None and skill_id not in skill_targets:
            raise ValueError(f"Question {question.question_id} cannot modify skill {skill_id!r} outside its scope.")


def _validate_example_scope(question: ClarificationQuestion, updates: dict[str, Any]) -> None:
    question_targets = set(question.target_object_ids or [])
    objective_targets = {object_id for object_id in question_targets if object_id.startswith("obj_")}
    misconception_targets = {object_id for object_id in question_targets if object_id.startswith("mc_")}
    asset_payload = updates.get("asset") or {}
    if not isinstance(asset_payload, dict):
        return

    if "objective_ids" in asset_payload and not set(asset_payload["objective_ids"]).issubset(objective_targets):
        raise ValueError(f"Question {question.question_id} cannot attach an asset to objectives outside its scope.")
    if "skill_ids" in asset_payload:
        raise ValueError(
            f"Question {question.question_id} cannot set asset skill_ids directly; they are derived from the targeted objectives."
        )
    if "misconception_ids" in asset_payload and not set(asset_payload["misconception_ids"]).issubset(
        misconception_targets
    ):
        raise ValueError(f"Question {question.question_id} cannot attach an asset to misconceptions outside its scope.")


def _validate_misconception_scope(question: ClarificationQuestion, misconception_id: str) -> None:
    question_targets = set(question.target_object_ids or [])
    if misconception_id not in question_targets:
        raise ValueError(
            f"Question {question.question_id} cannot modify misconception {misconception_id!r} outside its scope."
        )


def _first_matching_target(question: ClarificationQuestion, prefix: str) -> str | None:
    for object_id in question.target_object_ids or []:
        if object_id.startswith(prefix):
            return object_id
    return None
