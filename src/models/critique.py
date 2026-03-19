from __future__ import annotations

from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.models.common import StrictModel, dump_model_for_schema, validate_with_json_schema
from src.models.enums import IssueStatus, IssueType, PriorityLevel, ProposedAction

IssueId = Annotated[str, StringConstraints(pattern=r"^crit_[a-z0-9_]+$")]


class CritiqueIssue(StrictModel):
    issue_id: IssueId
    issue_type: IssueType
    severity: PriorityLevel
    description: str
    target_object_ids: list[str] = Field(min_length=1)
    proposed_action: ProposedAction
    auto_repairable: bool
    evidence: list[str] | None = None
    linked_question_id: str | None = None
    status: IssueStatus | None = None


class CritiqueArtifact(StrictModel):
    run_id: Annotated[str, StringConstraints(pattern=r"^run_[a-zA-Z0-9_]+$")]
    issues: list[CritiqueIssue]

    def validate_schema(self) -> None:
        validate_with_json_schema(dump_model_for_schema(self), "critique.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "CritiqueArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
