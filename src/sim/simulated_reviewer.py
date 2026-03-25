from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

from src.sim.openai_client import OpenAITextClient, model_for_role


def build_reviewer_commentary(
    *,
    selected_question: dict[str, Any],
    persona_results: list[dict[str, Any]],
    strict_summary: dict[str, Any],
    safe_summary: dict[str, Any],
    client: OpenAITextClient,
) -> dict[str, Any]:
    prompt = "\n".join(
        [
            "Review a bounded clarification trace for trust semantics in a SQL learning-ingestion pipeline.",
            "Comment briefly on whether the question is high-value, whether clarification helped, and whether trust boundaries stayed intact.",
            "Return JSON only with keys: overall_assessment, top_strengths, top_concerns, more_sme_needed, pedagogical_review_needed.",
            f"selected_question={json.dumps(selected_question)}",
            f"persona_results={json.dumps(_review_input(persona_results))}",
            f"strict_summary={json.dumps(strict_summary)}",
            f"safe_summary={json.dumps(safe_summary)}",
        ]
    )
    raw = client.generate_text(
        system_prompt=(
            "You are a concise reviewer. Comment only on the artifact evidence. "
            "Do not override deterministic launchability."
        ),
        user_prompt=prompt,
        model=model_for_role("reviewer"),
        max_output_tokens=320,
    )
    parsed = _extract_json(raw)
    return {
        "overall_assessment": parsed.get(
            "overall_assessment",
            "The clarification question is high-value because it tests whether the system accepts only bounded confirmation.",
        ),
        "top_strengths": parsed.get(
            "top_strengths",
            [
                "The deterministic validator remained authoritative.",
                "The trace makes acceptance vs rejection visible per persona.",
            ],
        ),
        "top_concerns": parsed.get(
            "top_concerns",
            ["Clarification can confirm a relation, but it still does not prove unsupported skill provenance."],
        ),
        "more_sme_needed": bool(parsed.get("more_sme_needed", False)),
        "pedagogical_review_needed": bool(parsed.get("pedagogical_review_needed", True)),
    }


def render_trace_report_markdown(
    *,
    selected_question: dict[str, Any],
    persona_results: list[dict[str, Any]],
    strict_summary: dict[str, Any],
    safe_summary: dict[str, Any],
    reviewer: dict[str, Any],
) -> str:
    accepted_personas = [item["persona"] for item in persona_results if item["deterministic_validation"]["accepted"]]
    follow_up_personas = [item["persona"] for item in persona_results if item["follow_up_needed"]]
    lines = [
        "# Clarification Trace Report",
        "",
        "## Summary",
        f"- Selected question: `{selected_question['question_id']}`",
        f"- Why selected: {selected_question['selection_reason']}",
        f"- Trust/confidence relevance: {selected_question['trust_reason']}",
        f"- Final conclusion: {selected_question['final_conclusion']}",
        "",
        "## Persona Comparison",
        "",
        "| persona | answer quality | interpreted as specific? | follow-up needed? | deterministically accepted? | oracle_confirmed allowed? | confidence impact | applied update? | reviewer takeaway |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for result in persona_results:
        lines.append(
            "| {persona} | {answer_quality} | {specific} | {follow_up} | {accepted} | {oracle_allowed} | {impact} | {applied} | {takeaway} |".format(
                persona=result["persona"],
                answer_quality=result["answer_quality"],
                specific="yes" if result["interpreted_proposal"]["specific_enough"] else "no",
                follow_up="yes" if result["follow_up_needed"] else "no",
                accepted="yes" if result["deterministic_validation"]["accepted"] else "no",
                oracle_allowed="yes" if result["oracle_confirmed_allowed"] else "no",
                impact=result["confidence_impact_short"],
                applied="yes" if result["applied_update"] else "no",
                takeaway=result["reviewer_takeaway"],
            )
        )
    lines.extend(
        [
            "",
            "## Persona Details",
            "",
        ]
    )
    for result in persona_results:
        lines.extend(
            [
                f"### {result['persona']}",
                "1. Question",
                f"   {selected_question['question_text']}",
                "2. Raw answer",
                f"   {result['raw_answer']}",
                "3. Interpreted structured proposal",
                "```json",
                json.dumps(result["interpreted_proposal"], indent=2),
                "```",
                "4. Deterministic validation result",
                "```json",
                json.dumps(result["deterministic_validation"], indent=2),
                "```",
                "5. Applied patch / no patch",
                f"   {result['applied_update_summary']}",
                "6. Confidence effect",
                f"   {result['confidence_effect']}",
                "7. Short reviewer note",
                f"   {result['reviewer_note']}",
                "",
            ]
        )
    lines.extend(
        [
            "## Boundary Summary",
            "- Good enough for bounded confirmation: an answer that names one explicit v0 decision, stays within the targeted objects, and survives deterministic validation.",
            "- Not good enough: vague preference, broad pedagogy commentary, or anything that leaves direction/strength unresolved.",
            f"- Personas accepted by the deterministic path: {', '.join(accepted_personas) if accepted_personas else 'none'}.",
            f"- Personas that needed a follow-up: {', '.join(follow_up_personas) if follow_up_personas else 'none'}.",
            "- Rejection remains visible whenever the interpreted proposal does not match the existing bounded oracle schema exactly enough.",
            "",
            "## Paired Trust Outcomes",
            f"- strict_block: launchable={strict_summary['launchable']} with blockers={strict_summary['launch_blockers']}",
            f"- safe_demote: launchable={safe_summary['launchable']} with blockers={safe_summary['launch_blockers']}",
            "- possible_trust_recovery_via_confirmation: clarification can justify an oracle-confirmed prerequisite edge, but it does not by itself prove unsupported skill provenance.",
            "",
            "## Reviewer Commentary",
            f"- Overall assessment: {reviewer['overall_assessment']}",
            f"- Top strengths: {', '.join(reviewer['top_strengths'])}",
            f"- Top concerns: {', '.join(reviewer['top_concerns'])}",
            f"- More SME clarification needed: {reviewer['more_sme_needed']}",
            f"- Pedagogical review still needed: {reviewer['pedagogical_review_needed']}",
        ]
    )
    return "\n".join(lines) + "\n"


def render_trace_report_html(markdown_report: str, *, title: str) -> str:
    body = escape(markdown_report).replace("\n", "<br>\n")
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{escape(title)}</title>"
        "<style>"
        "body{font-family:Georgia,serif;background:#f5f1e8;color:#1f1f1f;margin:0;padding:32px;}"
        ".card{background:#fffdf8;border:1px solid #d9d0c1;border-radius:12px;padding:24px;max-width:1100px;margin:0 auto;box-shadow:0 8px 24px rgba(0,0,0,.06);}"
        "h1,h2,h3{font-family:'Helvetica Neue',Arial,sans-serif;color:#2b3a42;}"
        "code,pre{font-family:Menlo,monospace;background:#f0ebe2;padding:2px 4px;border-radius:4px;}"
        "pre{white-space:pre-wrap;padding:12px;}"
        "</style></head><body><div class='card'>"
        f"{body}</div></body></html>"
    )


def write_trace_report_artifacts(output_dir: str | Path, *, markdown_report: str, summary: dict[str, Any]) -> dict[str, str]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_md = output_path / "clarification_trace_report.md"
    report_html = output_path / "clarification_trace_report.html"
    summary_json = output_path / "clarification_trace_summary.json"
    report_md.write_text(markdown_report, encoding="utf-8")
    report_html.write_text(
        render_trace_report_html(markdown_report, title="Clarification Trace Report"),
        encoding="utf-8",
    )
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {
        "report_md": str(report_md),
        "report_html": str(report_html),
        "summary_json": str(summary_json),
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


def _review_input(persona_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "persona": item["persona"],
            "follow_up_needed": item["follow_up_needed"],
            "accepted": item["deterministic_validation"]["accepted"],
            "oracle_confirmed_allowed": item["oracle_confirmed_allowed"],
            "applied_update": item["applied_update"],
            "confidence_effect": item["confidence_effect"],
        }
        for item in persona_results
    ]
