from __future__ import annotations

import json
from typing import Any

from src.clarify.oracle import OracleAnswerArtifact, OracleAnswerEntry, load_oracle_answers_payload
from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact, ClarificationQuestion
from src.models.critique import CritiqueIssue
from src.models.enums import QuestionType
from src.models.graph import GraphArtifact
from src.sim.openai_client import OpenAITextClient, model_for_role


def interpret_answer(
    *,
    question: ClarificationQuestion,
    issue: CritiqueIssue,
    raw_answer: str,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    client: OpenAITextClient,
) -> dict[str, Any]:
    try:
        llm_payload = _call_interpreter_model(
            question=question, issue=issue, raw_answer=raw_answer, graph=graph, assets=assets, client=client
        )
    except Exception:
        llm_payload = {}

    proposal = _normalize_proposal(question, raw_answer, llm_payload)
    return proposal


def validate_interpreted_proposal(
    *,
    proposal: dict[str, Any],
    question: ClarificationQuestion,
    questions_artifact: ClarificationArtifact,
) -> dict[str, Any]:
    candidate_answer = proposal.get("candidate_answer")
    if not candidate_answer:
        return {
            "accepted": False,
            "oracle_confirmed_allowed": False,
            "reason": "No structured candidate answer was produced.",
            "oracle_answers": None,
        }

    payload = {"run_id": questions_artifact.run_id, "answers": [candidate_answer]}
    try:
        answers = load_oracle_answers_payload(payload, questions_artifact)
    except Exception as exc:
        return {
            "accepted": False,
            "oracle_confirmed_allowed": False,
            "reason": str(exc),
            "oracle_answers": None,
        }

    return {
        "accepted": True,
        "oracle_confirmed_allowed": True,
        "reason": "Interpreted proposal is in-scope, specific, and schema-valid for deterministic update.",
        "oracle_answers": answers,
    }


def build_follow_up_prompt(question: ClarificationQuestion, proposal: dict[str, Any]) -> str:
    suggested = ", ".join(question.suggested_answers or [])
    reason = proposal.get("follow_up_reason") or "The first answer did not name one bounded update clearly enough."
    return (
        f"{reason} Please choose one explicit v0 decision only. "
        f"If you confirm a change, state the exact choice in one sentence. "
        f"Bounded options: {suggested or question.question_text}"
    )


def _call_interpreter_model(
    *,
    question: ClarificationQuestion,
    issue: CritiqueIssue,
    raw_answer: str,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    client: OpenAITextClient,
) -> dict[str, Any]:
    prompt = "\n".join(
        [
            "Interpret one SME clarification answer into a bounded candidate update proposal.",
            "Return JSON only.",
            f"question_type={question.question_type}",
            f"question={question.question_text}",
            f"issue={issue.description}",
            f"target_object_ids={json.dumps(question.target_object_ids or [])}",
            f"suggested_answers={json.dumps(question.suggested_answers or [])}",
            f"raw_answer={raw_answer}",
            "",
            "JSON shape:",
            "{",
            '  "specific_enough": true|false,',
            '  "follow_up_needed": true|false,',
            '  "follow_up_reason": "string or null",',
            '  "ambiguity_remaining": true|false,',
            '  "confidence": "low|medium|high",',
            '  "notes": "short note",',
            '  "candidate_answer": {"question_id": "...", "answer": "...", "updates": {...}, "target_object_ids": [...]} | null',
            "}",
        ]
    )
    raw = client.generate_text(
        system_prompt=(
            "You convert bounded SME answers into structured candidate proposals. "
            "Do not invent out-of-scope objects. If the answer is too vague, say follow_up_needed=true."
        ),
        user_prompt=prompt,
        model=model_for_role("interpreter"),
        max_output_tokens=350,
    )
    return _extract_json(raw)


def _normalize_proposal(
    question: ClarificationQuestion,
    raw_answer: str,
    llm_payload: dict[str, Any],
) -> dict[str, Any]:
    fallback = _fallback_proposal(question, raw_answer)
    candidate_answer = _normalize_candidate_answer(
        question,
        llm_payload.get("candidate_answer", fallback["candidate_answer"]),
        raw_answer,
    )
    proposal = {
        "question_id": question.question_id,
        "question_type": question.question_type,
        "specific_enough": llm_payload.get("specific_enough", fallback["specific_enough"]),
        "follow_up_needed": llm_payload.get("follow_up_needed", fallback["follow_up_needed"]),
        "follow_up_reason": llm_payload.get("follow_up_reason", fallback["follow_up_reason"]),
        "ambiguity_remaining": llm_payload.get("ambiguity_remaining", fallback["ambiguity_remaining"]),
        "confidence": llm_payload.get("confidence", fallback["confidence"]),
        "notes": llm_payload.get("notes", fallback["notes"]),
        "candidate_answer": candidate_answer,
    }
    if candidate_answer is not None:
        proposal["specific_enough"] = True
        proposal["follow_up_needed"] = False
        proposal["follow_up_reason"] = None
        proposal["ambiguity_remaining"] = False
    return proposal


def _fallback_proposal(question: ClarificationQuestion, raw_answer: str) -> dict[str, Any]:
    lowered = raw_answer.lower()
    if question.question_type in {QuestionType.MISSING_PREREQ.value, QuestionType.CONFLICT_RESOLUTION.value}:
        return _fallback_prereq(question, raw_answer, lowered)
    if question.question_type == QuestionType.DEPTH_CHOICE.value:
        for level in ("intro", "working", "reinforcement"):
            if level in lowered:
                return {
                    "specific_enough": True,
                    "follow_up_needed": False,
                    "follow_up_reason": None,
                    "ambiguity_remaining": False,
                    "confidence": "medium",
                    "notes": "Depth level extracted from raw answer.",
                    "candidate_answer": {
                        "question_id": question.question_id,
                        "answer": raw_answer,
                        "updates": {"depth_level": level},
                        "target_object_ids": question.target_object_ids,
                    },
                }
    return {
        "specific_enough": False,
        "follow_up_needed": True,
        "follow_up_reason": "The answer did not resolve the bounded update clearly enough.",
        "ambiguity_remaining": True,
        "confidence": "low",
        "notes": "Fallback parser could not derive a deterministic update.",
        "candidate_answer": None,
    }


def _fallback_prereq(question: ClarificationQuestion, raw_answer: str, lowered: str) -> dict[str, Any]:
    skill_targets = [object_id for object_id in (question.target_object_ids or []) if object_id.startswith("sql_")]
    from_skill = next((target for target in skill_targets if "order_by" in target), None) or (skill_targets[0] if skill_targets else None)
    to_skill = next((target for target in skill_targets if "limit" in target), None) or (skill_targets[-1] if skill_targets else None)
    relation_type = "hard_prereq" if any(token in lowered for token in ["hard", "must", "before", "comes first"]) else "soft_prereq"

    if "no prerequisite" in lowered or "no prereq" in lowered:
        return {
            "specific_enough": True,
            "follow_up_needed": False,
            "follow_up_reason": None,
            "ambiguity_remaining": False,
            "confidence": "medium",
            "notes": "Fallback parser interpreted the answer as no prerequisite.",
            "candidate_answer": {
                "question_id": question.question_id,
                "answer": raw_answer,
                "updates": {
                    "action": "remove",
                    "from_skill_id": from_skill,
                    "to_skill_id": to_skill,
                },
                "target_object_ids": question.target_object_ids,
            },
        }

    if ("order by" in lowered or "order_by" in lowered) and ("limit" in lowered) and (
        "before" in lowered
        or "come first" in lowered
        or "pair with" in lowered
        or "should use" in lowered
        or "prerequisite for" in lowered
        or "required before" in lowered
    ):
        return {
            "specific_enough": True,
            "follow_up_needed": False,
            "follow_up_reason": None,
            "ambiguity_remaining": False,
            "confidence": "medium",
            "notes": "Fallback parser extracted a prerequisite confirmation.",
            "candidate_answer": {
                "question_id": question.question_id,
                "answer": raw_answer,
                "updates": {
                    "action": "ensure",
                    "from_skill_id": from_skill,
                    "to_skill_id": to_skill,
                    "relation_type": relation_type,
                    "rationale": raw_answer[:200],
                },
                "target_object_ids": question.target_object_ids,
            },
        }

    return {
        "specific_enough": False,
        "follow_up_needed": True,
        "follow_up_reason": "The answer did not commit to a single prerequisite direction and strength.",
        "ambiguity_remaining": True,
        "confidence": "low",
        "notes": "Fallback parser could not derive a prerequisite update.",
        "candidate_answer": None,
    }


def _normalize_candidate_answer(
    question: ClarificationQuestion, candidate_answer: dict[str, Any] | None, raw_answer: str
) -> dict[str, Any] | None:
    if not isinstance(candidate_answer, dict):
        return None
    updates = candidate_answer.get("updates")
    if not isinstance(updates, dict):
        return None

    normalized_updates = dict(updates)
    if question.question_type in {QuestionType.MISSING_PREREQ.value, QuestionType.CONFLICT_RESOLUTION.value}:
        nested = normalized_updates.get("prerequisite") or normalized_updates.get("prerequisite_relation")
        if isinstance(nested, dict):
            strength = nested.get("strength", "soft")
            normalized_updates = {
                "action": "ensure",
                "from_skill_id": nested.get("from") or nested.get("from_skill_id"),
                "to_skill_id": nested.get("to") or nested.get("to_skill_id"),
                "relation_type": "hard_prereq" if strength == "hard" else "soft_prereq",
                "rationale": nested.get("rationale") or raw_answer[:200],
            }
    if question.question_type == QuestionType.DEPTH_CHOICE.value and "depth" in normalized_updates:
        normalized_updates = {"depth_level": normalized_updates["depth"]}

    return {
        "question_id": question.question_id,
        "answer": candidate_answer.get("answer") or raw_answer,
        "updates": normalized_updates,
        "target_object_ids": question.target_object_ids,
    }


def _extract_json(raw: str) -> dict[str, Any]:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end < start:
        return {}
    try:
        return json.loads(raw[start : end + 1])
    except json.JSONDecodeError:
        return {}
