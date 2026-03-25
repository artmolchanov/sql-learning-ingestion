from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer

from src.clarify.oracle import load_oracle_answers_payload
from src.models.assets import AssetsArtifact
from src.models.clarify import ClarificationArtifact
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact
from src.sim.answer_interpreter import build_follow_up_prompt, interpret_answer, validate_interpreted_proposal
from src.sim.openai_client import OpenAITextClient
from src.sim.simulated_reviewer import (
    build_reviewer_commentary,
    render_trace_report_markdown,
    write_trace_report_artifacts,
)
from src.sim.simulated_sme import simulate_sme_answer
from src.update.patcher import apply_oracle_answers


app = typer.Typer(add_completion=False)
DEFAULT_PERSONAS = ("clear_sme", "messy_sme", "uncertain_sme")


def run_simulated_clarification(
    *,
    run_dir: str | Path,
    output_dir: str | Path,
    question_id: str | None = None,
    personas: tuple[str, ...] = DEFAULT_PERSONAS,
    max_followups: int = 1,
) -> dict[str, Any]:
    run_path = Path(run_dir)
    output_path = Path(output_dir)
    graph, assets, critique, questions = _load_run_context(run_path)
    selected_question = _select_question(questions, question_id)
    issue = _issue_by_id(critique, selected_question.issue_id)
    client = OpenAITextClient.from_env()

    persona_results: list[dict[str, Any]] = []
    one_question_artifact = ClarificationArtifact.model_validate(
        {"run_id": questions.run_id, "questions": [selected_question.model_dump()]}
    )

    for persona_name in personas:
        persona_results.append(
            _run_persona_trace(
                persona_name=persona_name,
                question=selected_question,
                issue=issue,
                graph=graph,
                assets=assets,
                critique=critique,
                one_question_artifact=one_question_artifact,
                client=client,
                max_followups=max_followups,
            )
        )

    strict_summary = _paired_run_summary(run_path.parent / "run_demo_ablation_0002_strict")
    safe_summary = _paired_run_summary(run_path.parent / "run_demo_ablation_0002_safe")
    selected_summary = {
        "question_id": selected_question.question_id,
        "question_text": selected_question.question_text,
        "selection_reason": (
            "It is the closest high-value clarification question tied to sql_limit and tests whether confirmation "
            "can justify a bounded edge update without pretending to prove sql_limit itself."
        ),
        "trust_reason": (
            "A valid answer can justify an oracle-confirmed prerequisite edge into sql_limit, but it cannot fake "
            "source support for the sql_limit skill node."
        ),
        "final_conclusion": (
            "Only answers that name one explicit order_by -> limit decision survive deterministic validation. "
            "That can confirm the edge, but it does not repair sql_limit provenance."
        ),
    }
    reviewer = build_reviewer_commentary(
        selected_question=selected_summary,
        persona_results=persona_results,
        strict_summary=strict_summary,
        safe_summary=safe_summary,
        client=client,
    )

    trace_payload = {
        "run_id": run_path.name,
        "selected_question": selected_summary,
        "persona_results": persona_results,
        "strict_summary": strict_summary,
        "safe_summary": safe_summary,
        "reviewer": reviewer,
    }
    output_path.mkdir(parents=True, exist_ok=True)
    trace_json = output_path / "clarification_trace.json"
    trace_md = output_path / "clarification_trace.md"
    trace_json.write_text(json.dumps(trace_payload, indent=2), encoding="utf-8")
    trace_md.write_text(_render_trace_markdown(trace_payload), encoding="utf-8")

    report_md = render_trace_report_markdown(
        selected_question=selected_summary,
        persona_results=persona_results,
        strict_summary=strict_summary,
        safe_summary=safe_summary,
        reviewer=reviewer,
    )
    summary_payload = {
        "selected_question": selected_summary,
        "personas": [
            {
                "persona": item["persona"],
                "follow_up_needed": item["follow_up_needed"],
                "accepted": item["deterministic_validation"]["accepted"],
                "oracle_confirmed_allowed": item["oracle_confirmed_allowed"],
                "applied_update": item["applied_update"],
                "confidence_impact_short": item["confidence_impact_short"],
            }
            for item in persona_results
        ],
        "strict_summary": strict_summary,
        "safe_summary": safe_summary,
        "reviewer": reviewer,
    }
    report_paths = write_trace_report_artifacts(output_path, markdown_report=report_md, summary=summary_payload)
    return {
        "clarification_trace_json": str(trace_json),
        "clarification_trace_md": str(trace_md),
        "clarification_trace_summary_json": report_paths["summary_json"],
        "clarification_trace_report_md": report_paths["report_md"],
        "clarification_trace_report_html": report_paths["report_html"],
    }


def _run_persona_trace(
    *,
    persona_name: str,
    question,
    issue,
    graph: GraphArtifact,
    assets: AssetsArtifact,
    critique: CritiqueArtifact,
    one_question_artifact: ClarificationArtifact,
    client: OpenAITextClient,
    max_followups: int,
) -> dict[str, Any]:
    exchange = simulate_sme_answer(
        question=question, issue=issue, graph=graph, assets=assets, persona_name=persona_name, client=client
    )
    interpreted = interpret_answer(
        question=question, issue=issue, raw_answer=exchange["raw_sme_answer"], graph=graph, assets=assets, client=client
    )
    follow_up_needed = bool(interpreted["follow_up_needed"])
    follow_up_prompt = None
    follow_up_answer = None
    follow_up_count = 0
    if follow_up_needed and max_followups > 0:
        follow_up_prompt = build_follow_up_prompt(question, interpreted)
        follow_up_exchange = simulate_sme_answer(
            question=question,
            issue=issue,
            graph=graph,
            assets=assets,
            persona_name=persona_name,
            client=client,
            follow_up_prompt=follow_up_prompt,
        )
        follow_up_answer = follow_up_exchange["raw_sme_answer"]
        interpreted = interpret_answer(
            question=question,
            issue=issue,
            raw_answer=follow_up_answer,
            graph=graph,
            assets=assets,
            client=client,
        )
        follow_up_count = 1

    validation = validate_interpreted_proposal(
        proposal=interpreted, question=question, questions_artifact=one_question_artifact
    )
    applied_update = False
    applied_update_summary = "No patch applied."
    confidence_effect = "No confidence change."
    confidence_impact_short = "none"
    oracle_confirmed_allowed = False
    patch_log: list[dict[str, Any]] = []

    if validation["accepted"]:
        answers = validation["oracle_answers"]
        updated_graph, _, updated_critique, patch_log = apply_oracle_answers(
            graph, assets, critique, one_question_artifact, answers
        )
        patch_entry = patch_log[0]
        applied_update = bool(patch_entry.get("changed_object_ids"))
        oracle_confirmed_allowed = _has_oracle_confirmed(updated_graph, patch_entry.get("changed_object_ids", []))
        validation = {
            "accepted": patch_entry["verification"]["applied"],
            "oracle_confirmed_allowed": oracle_confirmed_allowed,
            "reason": validation["reason"],
            "verification": patch_entry["verification"],
            "issue_status_after": patch_entry["issue_update"]["after"]["status"],
        }
        if applied_update:
            applied_update_summary = patch_entry["summary"]
            confidence_effect = _describe_confidence_effect(
                question_id=question.question_id,
                changed_ids=patch_entry.get("changed_object_ids", []),
                updated_graph=updated_graph,
            )
            confidence_impact_short = _short_confidence_effect(changed_ids=patch_entry.get("changed_object_ids", []))
    else:
        validation = {
            "accepted": False,
            "oracle_confirmed_allowed": False,
            "reason": validation["reason"],
        }

    return {
        "persona": persona_name,
        "question_id": question.question_id,
        "raw_answer": exchange["raw_sme_answer"],
        "follow_up_needed": follow_up_needed,
        "follow_up_count": follow_up_count,
        "follow_up_prompt": follow_up_prompt,
        "follow_up_answer": follow_up_answer,
        "interpreted_proposal": interpreted,
        "deterministic_validation": validation,
        "oracle_confirmed_allowed": oracle_confirmed_allowed,
        "applied_update": applied_update,
        "applied_update_summary": applied_update_summary,
        "confidence_effect": confidence_effect,
        "confidence_impact_short": confidence_impact_short,
        "answer_quality": _answer_quality(interpreted, follow_up_count, applied_update),
        "reviewer_takeaway": _reviewer_takeaway(interpreted, applied_update, oracle_confirmed_allowed),
        "reviewer_note": _reviewer_note(interpreted, applied_update, oracle_confirmed_allowed, confidence_effect),
        "patch_log": patch_log,
    }


def _load_run_context(run_path: Path) -> tuple[GraphArtifact, AssetsArtifact, CritiqueArtifact, ClarificationArtifact]:
    graph_file = "graph_draft_repaired.json" if (run_path / "graph_draft_repaired.json").exists() else "graph_draft.json"
    assets_file = "assets_draft_repaired.json" if (run_path / "assets_draft_repaired.json").exists() else "assets_draft.json"
    graph = GraphArtifact.model_validate_and_schema(json.loads((run_path / graph_file).read_text(encoding="utf-8")))
    assets = AssetsArtifact.model_validate_and_schema(json.loads((run_path / assets_file).read_text(encoding="utf-8")))
    critique = CritiqueArtifact.model_validate_and_schema(json.loads((run_path / "critique.json").read_text(encoding="utf-8")))
    questions = ClarificationArtifact.model_validate_and_schema(
        json.loads((run_path / "clarification_questions.json").read_text(encoding="utf-8"))
    )
    return graph, assets, critique, questions


def _select_question(questions: ClarificationArtifact, question_id: str | None):
    if question_id is not None:
        for question in questions.questions:
            if question.question_id == question_id:
                return question
        raise ValueError(f"Question {question_id!r} was not found.")
    for question in questions.questions:
        if "sql_limit" in (question.target_object_ids or []):
            return question
    return questions.questions[0]


def _issue_by_id(critique: CritiqueArtifact, issue_id: str):
    for issue in critique.issues:
        if issue.issue_id == issue_id:
            return issue
    raise ValueError(f"Issue {issue_id!r} was not found.")


def _paired_run_summary(run_path: Path) -> dict[str, Any]:
    checklist = json.loads((run_path / "release_checklist.json").read_text(encoding="utf-8"))
    reconciliation = json.loads((run_path / "confidence_reconciliation.json").read_text(encoding="utf-8"))
    return {
        "run_id": run_path.name,
        "launchable": checklist["launchable"],
        "launch_blockers": checklist["launch_blockers"],
        "reconciliation_mode": reconciliation["mode"],
        "demoted_object_ids": reconciliation["demoted_object_ids"],
    }


def _render_trace_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Clarification Trace",
        "",
        f"Selected question: `{payload['selected_question']['question_id']}`",
        "",
    ]
    for item in payload["persona_results"]:
        lines.extend(
            [
                f"## {item['persona']}",
                f"- raw_answer: {item['raw_answer']}",
                f"- follow_up_needed: {item['follow_up_needed']}",
                "```json",
                json.dumps(item["interpreted_proposal"], indent=2),
                "```",
                "```json",
                json.dumps(item["deterministic_validation"], indent=2),
                "```",
                "",
            ]
        )
    return "\n".join(lines) + "\n"


def _has_oracle_confirmed(graph: GraphArtifact, changed_ids: list[str]) -> bool:
    changed_set = set(changed_ids)
    return any(mark.object_id in changed_set and "oracle_confirmed" in mark.reason_codes for mark in graph.confidence_marks)


def _describe_confidence_effect(*, question_id: str, changed_ids: list[str], updated_graph: GraphArtifact) -> str:
    if not changed_ids:
        return "No confidence change."
    marked = [
        mark.object_id
        for mark in updated_graph.confidence_marks
        if mark.object_id in set(changed_ids) and "oracle_confirmed" in mark.reason_codes
    ]
    if marked:
        return (
            f"Oracle-confirmed confidence support was added for {', '.join(marked)}. "
            "This confirms the bounded edge update only; it does not add source support to sql_limit."
        )
    return f"Objects changed for {question_id}, but no oracle-confirmed confidence mark was added."


def _short_confidence_effect(*, changed_ids: list[str]) -> str:
    return "oracle_confirmed edge" if changed_ids else "none"


def _answer_quality(interpreted: dict[str, Any], follow_up_count: int, applied_update: bool) -> str:
    if applied_update and follow_up_count == 0:
        return "strong"
    if applied_update and follow_up_count > 0:
        return "salvaged by follow-up"
    if interpreted["follow_up_needed"]:
        return "too vague"
    return "mixed"


def _reviewer_takeaway(interpreted: dict[str, Any], applied_update: bool, oracle_confirmed_allowed: bool) -> str:
    if applied_update and oracle_confirmed_allowed:
        return "Good enough to confirm the bounded edge only."
    if interpreted["follow_up_needed"]:
        return "Needs clearer wording before the deterministic path can act."
    return "Did not justify a bounded confirmation."


def _reviewer_note(
    interpreted: dict[str, Any], applied_update: bool, oracle_confirmed_allowed: bool, confidence_effect: str
) -> str:
    if applied_update and oracle_confirmed_allowed:
        return f"Accepted because the answer named one explicit scoped change. {confidence_effect}"
    return (
        "Rejected because the answer stayed ambiguous or under-specified, so the deterministic updater did not "
        "allow oracle_confirmed support."
    )


@app.command()
def main(
    run_dir: Path = typer.Option(..., "--run-dir"),
    output_dir: Path = typer.Option(..., "--output-dir"),
    question_id: str | None = typer.Option(None, "--question-id"),
    personas: str = typer.Option(",".join(DEFAULT_PERSONAS), "--personas"),
    max_followups: int = typer.Option(1, "--max-followups"),
) -> None:
    outputs = run_simulated_clarification(
        run_dir=run_dir,
        output_dir=output_dir,
        question_id=question_id,
        personas=tuple(item.strip() for item in personas.split(",") if item.strip()),
        max_followups=max_followups,
    )
    typer.echo(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    app()
