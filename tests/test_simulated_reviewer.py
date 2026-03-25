from __future__ import annotations

import json
from pathlib import Path

from src.sim.simulated_reviewer import render_trace_report_markdown, write_trace_report_artifacts


def test_reviewer_artifacts_are_written(tmp_path: Path) -> None:
    markdown = render_trace_report_markdown(
        selected_question={
            "question_id": "cq_missing_prereq_sql_order_by_sql_limit",
            "selection_reason": "Chosen because it touches sql_limit.",
            "trust_reason": "It can confirm an edge but not fake skill provenance.",
            "final_conclusion": "Only bounded confirmation should pass.",
            "question_text": "Should order by precede limit?",
        },
        persona_results=[
            {
                "persona": "clear_sme",
                "answer_quality": "strong",
                "interpreted_proposal": {"specific_enough": True},
                "follow_up_needed": False,
                "deterministic_validation": {"accepted": True},
                "oracle_confirmed_allowed": True,
                "confidence_impact_short": "oracle_confirmed edge",
                "applied_update": True,
                "reviewer_takeaway": "Accepted bounded confirmation.",
                "raw_answer": "Make it a hard prerequisite.",
                "applied_update_summary": "Applied edge update.",
                "confidence_effect": "Oracle-confirmed edge only.",
                "reviewer_note": "Good bounded confirmation.",
            }
        ],
        strict_summary={"launchable": False, "launch_blockers": ["unsupported_high_confidence_additions"]},
        safe_summary={"launchable": True, "launch_blockers": []},
        reviewer={
            "overall_assessment": "Useful trace.",
            "top_strengths": ["Clear boundary"],
            "top_concerns": ["Skill provenance still unresolved"],
            "more_sme_needed": False,
            "pedagogical_review_needed": True,
        },
    )

    outputs = write_trace_report_artifacts(
        tmp_path,
        markdown_report=markdown,
        summary={"summary": "ok"},
    )

    assert Path(outputs["report_md"]).exists()
    assert Path(outputs["report_html"]).exists()
    assert Path(outputs["summary_json"]).exists()
    summary = json.loads(Path(outputs["summary_json"]).read_text(encoding="utf-8"))
    assert summary["summary"] == "ok"
