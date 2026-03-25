from __future__ import annotations

from copy import deepcopy

from src.clarify.oracle import OracleAnswerArtifact, OracleAnswerEntry
from src.graph.ids import make_stable_id
from src.graph.integrity import validate_graph_artifacts
from src.models.assets import AssetsArtifact, LearningAsset
from src.models.clarify import ClarificationArtifact, ClarificationQuestion
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact, PrerequisiteEdge
from src.update.confidence import apply_oracle_confidence_mark
from src.update.issue_status import update_issue_from_oracle


def apply_oracle_answers(
    graph: GraphArtifact,
    assets: AssetsArtifact,
    critique: CritiqueArtifact,
    questions: ClarificationArtifact,
    oracle_answers: OracleAnswerArtifact,
) -> tuple[GraphArtifact, AssetsArtifact, CritiqueArtifact, list[dict[str, object]]]:
    graph_payload = graph.model_dump()
    assets_payload = assets.model_dump()
    critique_model = critique
    question_by_id = {question.question_id: question for question in questions.questions}

    patch_log: list[dict[str, object]] = []
    for answer in sorted(oracle_answers.answers, key=lambda item: item.question_id):
        question = question_by_id[answer.question_id]
        before_graph = deepcopy(graph_payload)
        before_assets = deepcopy(assets_payload)
        critique_before = critique_model
        entry = _apply_answer(answer, question, graph_payload, assets_payload, critique_model)
        critique_model = entry.pop("_critique_model")
        entry["before"] = {
            "graph_changed": before_graph != graph_payload,
            "assets_changed": before_assets != assets_payload,
            "issue_status": _issue_status_for(critique_before, question.issue_id),
        }
        entry["after"] = {
            "graph_changed": before_graph != graph_payload,
            "assets_changed": before_assets != assets_payload,
            "issue_status": _issue_status_for(critique_model, question.issue_id),
        }
        patch_log.append(entry)

    repaired_graph = GraphArtifact.model_validate_and_schema(graph_payload)
    repaired_assets = AssetsArtifact.model_validate_and_schema(assets_payload)
    return repaired_graph, repaired_assets, critique_model, patch_log


def _apply_answer(
    answer: OracleAnswerEntry,
    question: ClarificationQuestion,
    graph_payload: dict,
    assets_payload: dict,
    critique: CritiqueArtifact,
) -> dict[str, object]:
    if question.question_type == "depth_choice":
        changed_ids = _apply_depth_choice(answer, question, graph_payload)
        issue_status, verification = _determine_oracle_issue_status(
            question, graph_payload, assets_payload, changed_ids, expected_change=bool(changed_ids)
        )
        updated_critique, issue_delta = update_issue_from_oracle(
            critique, issue_id=question.issue_id, question_id=question.question_id, status=issue_status
        )
        return {
            "_critique_model": updated_critique,
            "question_id": question.question_id,
            "issue_id": question.issue_id,
            "action": "apply_depth_choice",
            "rule_name": "oracle_confirm_skill_depth",
            "reason": answer.answer,
            "target_object_ids": list(question.target_object_ids or []),
            "changed_object_ids": changed_ids,
            "issue_update": issue_delta,
            "verification": verification,
            "summary": f"Applied oracle depth decision to {', '.join(changed_ids)}.",
        }

    if question.question_type in {"missing_prereq", "conflict_resolution"}:
        changed_ids = _apply_prerequisite_update(answer, graph_payload)
        issue_status, verification = _determine_oracle_issue_status(
            question, graph_payload, assets_payload, changed_ids, expected_change=True
        )
        updated_critique, issue_delta = update_issue_from_oracle(
            critique, issue_id=question.issue_id, question_id=question.question_id, status=issue_status
        )
        return {
            "_critique_model": updated_critique,
            "question_id": question.question_id,
            "issue_id": question.issue_id,
            "action": "apply_prerequisite_update",
            "rule_name": "oracle_confirm_prerequisite_relation",
            "reason": answer.answer,
            "target_object_ids": list(question.target_object_ids or []),
            "changed_object_ids": changed_ids,
            "issue_update": issue_delta,
            "verification": verification,
            "summary": f"Applied oracle prerequisite update for {question.question_id}.",
        }

    if question.question_type == "misconception_check":
        changed_ids = _apply_misconception_update(answer, question, graph_payload)
        issue_status, verification = _determine_oracle_issue_status(
            question, graph_payload, assets_payload, changed_ids, expected_change=bool(changed_ids)
        )
        updated_critique, issue_delta = update_issue_from_oracle(
            critique, issue_id=question.issue_id, question_id=question.question_id, status=issue_status
        )
        return {
            "_critique_model": updated_critique,
            "question_id": question.question_id,
            "issue_id": question.issue_id,
            "action": "apply_misconception_update",
            "rule_name": "oracle_confirm_misconception_priority",
            "reason": answer.answer,
            "target_object_ids": list(question.target_object_ids or []),
            "changed_object_ids": changed_ids,
            "issue_update": issue_delta,
            "verification": verification,
            "summary": f"Applied oracle misconception update for {', '.join(changed_ids)}.",
        }

    if question.question_type == "missing_example":
        changed_ids, issue_status = _apply_missing_example_update(answer, question, graph_payload, assets_payload)
        issue_status, verification = _determine_oracle_issue_status(
            question,
            graph_payload,
            assets_payload,
            changed_ids,
            expected_change=(answer.updates or {}).get("example_required", False) or bool(changed_ids),
            requested_status=issue_status,
        )
        updated_critique, issue_delta = update_issue_from_oracle(
            critique, issue_id=question.issue_id, question_id=question.question_id, status=issue_status
        )
        return {
            "_critique_model": updated_critique,
            "question_id": question.question_id,
            "issue_id": question.issue_id,
            "action": "apply_example_requirement_update",
            "rule_name": "oracle_confirm_example_requirement",
            "reason": answer.answer,
            "target_object_ids": list(question.target_object_ids or []),
            "changed_object_ids": changed_ids,
            "issue_update": issue_delta,
            "verification": verification,
            "summary": f"Applied oracle example requirement update for {question.question_id}.",
        }

    raise ValueError(f"Unsupported clarification question type for update: {question.question_type}")


def _apply_depth_choice(answer: OracleAnswerEntry, question: ClarificationQuestion, graph_payload: dict) -> list[str]:
    depth_level = answer.updates["depth_level"]
    changed_ids: list[str] = []
    for skill in graph_payload["skill_nodes"]:
        if skill["skill_id"] not in (question.target_object_ids or []):
            continue
        if skill["depth_level"] != depth_level:
            skill["depth_level"] = depth_level
        confidence_delta = apply_oracle_confidence_mark(
            graph_payload,
            skill["skill_id"],
            confidence="high",
            note="Depth confirmed by oracle.",
            scope_validated=True,
            specific_update=True,
            deterministically_accepted=True,
        )
        if confidence_delta["action"] in {"added", "updated"}:
            changed_ids.append(skill["skill_id"])
    return sorted(set(changed_ids))


def _apply_prerequisite_update(answer: OracleAnswerEntry, graph_payload: dict) -> list[str]:
    updates = answer.updates or {}
    action = updates.get("action", "ensure")
    if action == "remove":
        removed = _remove_prerequisite_edge(graph_payload, updates)
        return [removed] if removed else []

    from_skill_id = updates["from_skill_id"]
    to_skill_id = updates["to_skill_id"]
    relation_type = updates["relation_type"]
    rationale = updates["rationale"]
    for edge in graph_payload["prerequisite_edges"]:
        if edge["from_skill_id"] != from_skill_id or edge["to_skill_id"] != to_skill_id:
            continue
        edge["relation_type"] = relation_type
        edge["rationale"] = rationale
        edge["confidence"] = "high"
        apply_oracle_confidence_mark(
            graph_payload,
            edge["edge_id"],
            confidence="high",
            note="Prerequisite confirmed by oracle.",
            scope_validated=True,
            specific_update=True,
            deterministically_accepted=True,
        )
        return [edge["edge_id"]]

    existing_ids = {edge["edge_id"] for edge in graph_payload["prerequisite_edges"]}
    edge_id = make_stable_id("edge", f"{from_skill_id}_to_{to_skill_id}", existing_ids)
    graph_payload["prerequisite_edges"].append(
        PrerequisiteEdge.model_validate(
            {
                "edge_id": edge_id,
                "from_skill_id": from_skill_id,
                "to_skill_id": to_skill_id,
                "relation_type": relation_type,
                "rationale": rationale,
                "confidence": "high",
            }
        ).model_dump()
    )
    apply_oracle_confidence_mark(
        graph_payload,
        edge_id,
        confidence="high",
        note="Prerequisite confirmed by oracle.",
        scope_validated=True,
        specific_update=True,
        deterministically_accepted=True,
    )
    return [edge_id]


def _remove_prerequisite_edge(graph_payload: dict, updates: dict) -> str | None:
    edge_id = updates.get("edge_id")
    from_skill_id = updates.get("from_skill_id")
    to_skill_id = updates.get("to_skill_id")
    kept_edges = []
    removed_edge_id = None
    for edge in graph_payload["prerequisite_edges"]:
        matches = False
        if edge_id and edge["edge_id"] == edge_id:
            matches = True
        if from_skill_id and to_skill_id and edge["from_skill_id"] == from_skill_id and edge["to_skill_id"] == to_skill_id:
            matches = True
        if matches and removed_edge_id is None:
            removed_edge_id = edge["edge_id"]
            continue
        kept_edges.append(edge)
    graph_payload["prerequisite_edges"] = kept_edges
    return removed_edge_id


def _apply_misconception_update(
    answer: OracleAnswerEntry, question: ClarificationQuestion, graph_payload: dict
) -> list[str]:
    updates = answer.updates or {}
    misconception_id = updates.get("misconception_id") or _first_target(question, "mc_")
    severity = updates["severity"]
    changed_ids: list[str] = []
    for misconception in graph_payload["misconceptions"]:
        if misconception["misconception_id"] != misconception_id:
            continue
        misconception["severity"] = severity
        confidence = updates.get("confidence", "high")
        misconception["confidence"] = confidence
        apply_oracle_confidence_mark(
            graph_payload,
            misconception_id,
            confidence=confidence,
            note="Misconception priority confirmed by oracle.",
            scope_validated=True,
            specific_update=True,
            deterministically_accepted=True,
        )
        changed_ids.append(misconception_id)
        break
    if not changed_ids:
        raise ValueError(f"Could not find misconception {misconception_id!r} to update.")
    return changed_ids


def _apply_missing_example_update(
    answer: OracleAnswerEntry,
    question: ClarificationQuestion,
    graph_payload: dict,
    assets_payload: dict,
) -> tuple[list[str], str]:
    updates = answer.updates or {}
    objective_ids = [object_id for object_id in (question.target_object_ids or []) if object_id.startswith("obj_")]
    if not updates["example_required"]:
        changed_ids: list[str] = []
        for objective_id in objective_ids:
            apply_oracle_confidence_mark(
                graph_payload,
                objective_id,
                confidence="high",
                note="Oracle confirmed no extra example is required for v0.",
                scope_validated=True,
                specific_update=True,
                deterministically_accepted=True,
            )
            changed_ids.append(objective_id)
        return changed_ids, "closed"

    asset_payload = updates["asset"]
    existing_asset_ids = {asset["asset_id"] for asset in assets_payload["assets"]}
    title = asset_payload["title"]
    asset_id = make_stable_id("asset", title, existing_asset_ids)
    skill_ids = asset_payload.get("skill_ids") or _skill_ids_for_objectives(graph_payload, objective_ids)
    new_asset = LearningAsset.model_validate(
        {
            "asset_id": asset_id,
            "asset_type": asset_payload.get("asset_type", "worked_example"),
            "title": title,
            "skill_ids": skill_ids,
            "objective_ids": asset_payload.get("objective_ids", objective_ids),
            "body": asset_payload["body"],
            "source_origin": asset_payload.get("source_origin", "generated"),
            "status": asset_payload.get("status", "draft"),
            "misconception_ids": asset_payload.get("misconception_ids"),
            "confidence": asset_payload.get("confidence", "high"),
        }
    ).model_dump()
    assets_payload["assets"].append(new_asset)
    for objective_id in objective_ids:
        apply_oracle_confidence_mark(
            graph_payload,
            objective_id,
            confidence="high",
            note="Oracle confirmed worked example coverage.",
            scope_validated=True,
            specific_update=True,
            deterministically_accepted=True,
        )
    return [asset_id], "closed"


def _skill_ids_for_objectives(graph_payload: dict, objective_ids: list[str]) -> list[str]:
    skill_ids = {
        objective["skill_id"]
        for objective in graph_payload["learning_objectives"]
        if objective["objective_id"] in objective_ids
    }
    if not skill_ids:
        raise ValueError(f"Could not resolve skills for objective ids: {objective_ids!r}")
    return sorted(skill_ids)


def _first_target(question: ClarificationQuestion, prefix: str) -> str | None:
    for object_id in question.target_object_ids or []:
        if object_id.startswith(prefix):
            return object_id
    return None


def _issue_status_for(critique: CritiqueArtifact, issue_id: str) -> str | None:
    for issue in critique.issues:
        if issue.issue_id == issue_id:
            return issue.status
    return None


def _determine_oracle_issue_status(
    question: ClarificationQuestion,
    graph_payload: dict,
    assets_payload: dict,
    changed_ids: list[str],
    *,
    expected_change: bool,
    requested_status: str = "closed",
) -> tuple[str, dict[str, object]]:
    if expected_change and not changed_ids:
        return "needs_oracle", {"applied": False, "integrity_issues": ["no_effective_change"]}

    graph = GraphArtifact.model_validate_and_schema(graph_payload)
    assets = AssetsArtifact.model_validate_and_schema(assets_payload)
    scoped_targets = set(question.target_object_ids or []) | set(changed_ids)
    integrity_issues = [
        issue
        for issue in validate_graph_artifacts(graph, assets)
        if issue.object_id in scoped_targets
    ]
    if integrity_issues:
        return (
            "needs_oracle",
            {
                "applied": True,
                "integrity_issues": [
                    {"code": issue.code, "object_id": issue.object_id, "message": issue.message}
                    for issue in integrity_issues
                ],
            },
        )
    return requested_status, {"applied": True, "integrity_issues": []}
