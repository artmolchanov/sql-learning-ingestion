from __future__ import annotations

from copy import deepcopy

from src.models.critique import CritiqueArtifact


def update_issue_from_oracle(
    critique: CritiqueArtifact,
    *,
    issue_id: str,
    question_id: str,
    status: str,
) -> tuple[CritiqueArtifact, dict[str, object]]:
    payload = critique.model_dump()
    before_issue = None
    after_issue = None
    for issue in payload["issues"]:
        if issue["issue_id"] != issue_id:
            continue
        before_issue = deepcopy(issue)
        issue["linked_question_id"] = question_id
        issue["status"] = status
        after_issue = deepcopy(issue)
        break
    if before_issue is None or after_issue is None:
        raise ValueError(f"Could not find critique issue {issue_id!r} for oracle update.")
    return CritiqueArtifact.model_validate_and_schema(payload), {"before": before_issue, "after": after_issue}
