from __future__ import annotations

from typing import Any

from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationQuestion
from src.models.critique import CritiqueIssue
from src.models.graph import GraphArtifact
from src.sim.openai_client import OpenAITextClient, model_for_role
from src.sim.personas import Persona, get_persona


def simulate_sme_answer(
    *,
    question: ClarificationQuestion,
    issue: CritiqueIssue,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    persona_name: str,
    client: OpenAITextClient,
    follow_up_prompt: str | None = None,
) -> dict[str, Any]:
    persona = get_persona(persona_name)
    prompt = _build_user_prompt(question=question, issue=issue, graph=graph, assets=assets, follow_up_prompt=follow_up_prompt)
    raw_answer = client.generate_text(
        system_prompt=_system_prompt(persona),
        user_prompt=prompt,
        model=model_for_role("sme"),
        max_output_tokens=220,
    ).strip()
    return {
        "persona": persona.name,
        "system_question": question.question_text if follow_up_prompt is None else follow_up_prompt,
        "raw_sme_answer": raw_answer,
    }


def _system_prompt(persona: Persona) -> str:
    return (
        f"{persona.role_prompt} "
        "Stay inside the bounded single-table SQL v0 domain. "
        "Do not output JSON, patches, or schema fields. "
        "Answer in natural language only, under 120 words."
    )


def _build_user_prompt(
    *,
    question: ClarificationQuestion,
    issue: CritiqueIssue,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    follow_up_prompt: str | None,
) -> str:
    context_lines = [
        f"Question type: {question.question_type}",
        f"Blocking level: {question.blocking_level}",
        f"Issue: {issue.description}",
        f"Target objects: {', '.join(question.target_object_ids or [])}",
    ]
    for object_id in question.target_object_ids or []:
        context_lines.append(_object_summary(graph, assets, object_id))

    prompt_lines = [
        "You are answering one bounded clarification question about the current draft graph.",
        "Use only the current artifact context and reasonable SME judgment for v0 scope.",
        "If the answer depends on teaching choice, say so explicitly.",
        "",
        *context_lines,
        "",
        f"Question: {question.question_text}",
    ]
    if question.suggested_answers:
        prompt_lines.append(f"Suggested bounded answers: {', '.join(question.suggested_answers)}")
    if follow_up_prompt:
        prompt_lines.extend(["", f"Follow-up: {follow_up_prompt}"])
    return "\n".join(prompt_lines)


def _object_summary(graph: GraphArtifact, assets: AssetsArtifact, object_id: str) -> str:
    if object_id.startswith("sql_"):
        for skill in graph.skill_nodes:
            if skill.skill_id == object_id:
                return (
                    f"Skill {skill.skill_id}: name={skill.name}; depth={skill.depth_level}; "
                    f"confidence={skill.confidence}; source_refs={bool(skill.source_refs)}"
                )
    if object_id.startswith("obj_"):
        for objective in graph.learning_objectives:
            if objective.objective_id == object_id:
                return f"Objective {objective.objective_id}: {objective.statement}"
    if object_id.startswith("mc_"):
        for misconception in graph.misconceptions:
            if misconception.misconception_id == object_id:
                return (
                    f"Misconception {misconception.misconception_id}: label={misconception.label}; "
                    f"severity={misconception.severity}; confidence={misconception.confidence}"
                )
    asset_links = [asset.asset_id for asset in assets.assets if object_id in asset.skill_ids or object_id in asset.objective_ids]
    return f"Object {object_id}: linked_assets={asset_links}"
