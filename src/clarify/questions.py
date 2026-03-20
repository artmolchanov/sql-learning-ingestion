from __future__ import annotations

from dataclasses import dataclass

from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact, ClarificationQuestion
from src.models.critique import CritiqueArtifact, CritiqueIssue
from src.models.enums import BlockingLevel, QuestionType
from src.models.graph import GraphArtifact


QUESTION_BUDGET = 5


@dataclass(frozen=True, slots=True)
class QuestionDraft:
    issue_id: str
    question_type: str
    blocking_level: str
    question_text: str
    why_needed: str
    target_object_ids: tuple[str, ...]
    suggested_answers: tuple[str, ...] = ()
    sort_key: tuple[int, int, str] = (0, 0, "")
    group_key: tuple[str, tuple[str, ...]] = ("", ())


def generate_clarification_questions(
    run_id: str,
    critique: CritiqueArtifact,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    max_questions: int = QUESTION_BUDGET,
) -> ClarificationArtifact:
    question_drafts: list[QuestionDraft] = []
    for issue in critique.issues:
        if not _issue_needs_question(issue):
            continue
        draft = _build_question_draft(issue, graph, assets)
        if draft is None:
            continue
        question_drafts.append(draft)

    deduped_questions: list[QuestionDraft] = []
    seen_group_keys: set[tuple[str, tuple[str, ...]]] = set()
    for draft in sorted(question_drafts, key=lambda item: item.sort_key):
        if draft.group_key in seen_group_keys:
            continue
        seen_group_keys.add(draft.group_key)
        deduped_questions.append(draft)
        if len(deduped_questions) >= max_questions:
            break

    questions = [
        ClarificationQuestion.model_validate(
            {
                "question_id": _question_id(draft),
                "issue_id": draft.issue_id,
                "question_text": draft.question_text,
                "question_type": draft.question_type,
                "why_needed": draft.why_needed,
                "blocking_level": draft.blocking_level,
                "suggested_answers": list(draft.suggested_answers) or None,
                "target_object_ids": list(draft.target_object_ids) or None,
            }
        ).model_dump()
        for draft in deduped_questions
    ]
    return ClarificationArtifact.model_validate_and_schema({"run_id": run_id, "questions": questions})


def _issue_needs_question(issue: CritiqueIssue) -> bool:
    if issue.status not in {None, "open", "needs_oracle"}:
        return False
    if issue.severity not in {"high", "medium"}:
        return False
    if issue.proposed_action not in {"ask_oracle", "manual_review"} and issue.status != "needs_oracle":
        return False
    return True


def _build_question_draft(
    issue: CritiqueIssue, graph: GraphArtifact, assets: AssetsArtifact
) -> QuestionDraft | None:
    # v0 defers missing_concept questions because the updater does not invent
    # new concept/objective structure from oracle input.
    if issue.issue_type in {"missing_objective", "missing_evidence"}:
        return None
    if issue.issue_type == "missing_prereq":
        return _build_missing_prereq_question(issue, graph)
    if issue.issue_type == "wrong_prereq_direction":
        return _build_wrong_direction_question(issue, graph)
    if issue.issue_type == "low_confidence" and _is_group_by_depth_issue(issue, graph):
        return _build_depth_choice_question(issue, graph)
    if issue.issue_type == "asset_gap" and _is_example_requirement_issue(issue, assets):
        return _build_missing_example_question(issue, graph)
    if issue.issue_type in {"missing_misconception", "unsupported_claim"} and any(
        object_id.startswith("mc_") for object_id in issue.target_object_ids
    ):
        return _build_misconception_question(issue, graph)
    if issue.issue_type == "graph_integrity" and _looks_like_conflict_issue(issue):
        return _build_conflict_resolution_question(issue, graph)
    return None


def _build_missing_prereq_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.MISSING_PREREQ.value,
        blocking_level=BlockingLevel.BLOCKING.value,
        question_text=f"Should {target_label} have an explicit prerequisite relation in v0? If yes, confirm the direction and strength.",
        why_needed="The current graph lacks a confirmed prerequisite decision for a blocking dependency.",
        target_object_ids=target_ids,
        suggested_answers=(
            "Add a hard prerequisite",
            "Add a soft prerequisite",
            "No prerequisite is needed",
        ),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.MISSING_PREREQ.value, tuple(sorted(target_ids))),
    )


def _build_wrong_direction_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.CONFLICT_RESOLUTION.value,
        blocking_level=BlockingLevel.BLOCKING.value,
        question_text=f"Resolve the prerequisite conflict around {target_label}: which direction should the dependency go in v0?",
        why_needed="The current prerequisite direction is ambiguous and affects graph legality.",
        target_object_ids=target_ids,
        suggested_answers=(
            "Keep the current direction",
            "Reverse the edge direction",
            "Remove the prerequisite relation",
        ),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.CONFLICT_RESOLUTION.value, tuple(sorted(target_ids))),
    )


def _build_depth_choice_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.DEPTH_CHOICE.value,
        blocking_level=BlockingLevel.IMPORTANT.value,
        question_text=f"For {target_label}, what depth should v0 keep: intro, working, or reinforcement?",
        why_needed="The current artifacts do not pin down the intended depth boundary with enough support.",
        target_object_ids=target_ids,
        suggested_answers=("intro", "working", "reinforcement"),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.DEPTH_CHOICE.value, tuple(sorted(target_ids))),
    )


def _build_missing_example_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.MISSING_EXAMPLE.value,
        blocking_level=BlockingLevel.IMPORTANT.value,
        question_text=f"Does {target_label} require a concrete worked example in v0, or is the current weak coverage sufficient?",
        why_needed="The objective is structurally covered only weakly, so the remaining gap is whether an explicit example is required.",
        target_object_ids=target_ids,
        suggested_answers=("Worked example required", "Current weak coverage is sufficient"),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.MISSING_EXAMPLE.value, tuple(sorted(target_ids))),
    )


def _build_misconception_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.MISCONCEPTION_CHECK.value,
        blocking_level=BlockingLevel.IMPORTANT.value,
        question_text=f"For {target_label}, confirm whether this misconception should stay explicit in v0 and how severe it is.",
        why_needed="The current misconception priority is unresolved and should not be guessed deterministically.",
        target_object_ids=target_ids,
        suggested_answers=("Keep high severity", "Downgrade to medium severity", "Drop from v0"),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.MISCONCEPTION_CHECK.value, tuple(sorted(target_ids))),
    )


def _build_conflict_resolution_question(issue: CritiqueIssue, graph: GraphArtifact) -> QuestionDraft:
    target_ids = tuple(issue.target_object_ids)
    target_label = ", ".join(_object_label(graph, object_id) for object_id in target_ids)
    return QuestionDraft(
        issue_id=issue.issue_id,
        question_type=QuestionType.CONFLICT_RESOLUTION.value,
        blocking_level=_blocking_level_for_issue(issue),
        question_text=f"Resolve the conflict around {target_label}. Which explicit structural decision should the updater apply?",
        why_needed="The issue is unresolved and cannot be safely repaired without an explicit oracle decision.",
        target_object_ids=target_ids,
        suggested_answers=("Keep current structure", "Apply the proposed change", "Leave unresolved for manual review"),
        sort_key=_question_sort_key(issue),
        group_key=(QuestionType.CONFLICT_RESOLUTION.value, tuple(sorted(target_ids))),
    )


def _is_group_by_depth_issue(issue: CritiqueIssue, graph: GraphArtifact) -> bool:
    description = issue.description.lower()
    if "group by" in description or "depth" in description:
        return True
    skill_names = {
        skill.skill_id: skill.name.lower()
        for skill in graph.skill_nodes
    }
    return any("group by" in skill_names.get(object_id, "") for object_id in issue.target_object_ids)


def _is_example_requirement_issue(issue: CritiqueIssue, assets: AssetsArtifact) -> bool:
    if "objective_missing_asset" not in (issue.evidence or []):
        return False
    objective_id = issue.target_object_ids[0]
    linked_assets = [asset for asset in assets.assets if objective_id in asset.objective_ids]
    if not linked_assets:
        return False
    if any(asset.asset_type == "worked_example" and asset.source_origin != "repaired" for asset in linked_assets):
        return False
    description = issue.description.lower()
    return any(asset.source_origin == "repaired" for asset in linked_assets) and (
        "example" in description or "worked example" in description or "weak" in description
    )


def _looks_like_conflict_issue(issue: CritiqueIssue) -> bool:
    description = issue.description.lower()
    evidence = set(issue.evidence or [])
    return "conflict" in description or "direction" in description or "conflicting_sources" in evidence


def _blocking_level_for_issue(issue: CritiqueIssue) -> str:
    if issue.severity == "high":
        return BlockingLevel.BLOCKING.value
    if issue.severity == "medium":
        return BlockingLevel.IMPORTANT.value
    return BlockingLevel.NICE_TO_HAVE.value


def _question_sort_key(issue: CritiqueIssue) -> tuple[int, int, str]:
    blocking_rank = {"high": 0, "medium": 1, "low": 2}
    type_rank = {
        "missing_prereq": 0,
        "wrong_prereq_direction": 1,
        "graph_integrity": 2,
        "low_confidence": 3,
        "asset_gap": 4,
        "missing_misconception": 5,
        "unsupported_claim": 6,
    }
    return (
        blocking_rank.get(issue.severity, 9),
        type_rank.get(issue.issue_type, 9),
        issue.issue_id,
    )


def _question_id(draft: QuestionDraft) -> str:
    suffix = "_".join(object_id.replace("-", "_") for object_id in draft.target_object_ids) or draft.issue_id
    return f"cq_{draft.question_type}_{suffix}"


def _object_label(graph: GraphArtifact, object_id: str) -> str:
    skill_by_id = {skill.skill_id: skill.name for skill in graph.skill_nodes}
    objective_by_id = {objective.objective_id: objective.statement for objective in graph.learning_objectives}
    misconception_by_id = {
        misconception.misconception_id: misconception.label for misconception in graph.misconceptions
    }
    edge_by_id = {edge.edge_id: edge for edge in graph.prerequisite_edges}

    if object_id in skill_by_id:
        return f"skill '{skill_by_id[object_id]}'"
    if object_id in objective_by_id:
        return f"objective '{objective_by_id[object_id]}'"
    if object_id in misconception_by_id:
        return f"misconception '{misconception_by_id[object_id]}'"
    if object_id in edge_by_id:
        edge = edge_by_id[object_id]
        from_name = skill_by_id.get(edge.from_skill_id, edge.from_skill_id)
        to_name = skill_by_id.get(edge.to_skill_id, edge.to_skill_id)
        return f"edge '{from_name} -> {to_name}'"
    return object_id
