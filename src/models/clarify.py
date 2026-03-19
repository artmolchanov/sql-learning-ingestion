from __future__ import annotations

from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.models.common import StrictModel, dump_model_for_schema, validate_with_json_schema
from src.models.critique import IssueId
from src.models.enums import BlockingLevel, QuestionType

QuestionId = Annotated[str, StringConstraints(pattern=r"^cq_[a-z0-9_]+$")]


class ClarificationQuestion(StrictModel):
    question_id: QuestionId
    issue_id: IssueId
    question_text: str
    question_type: QuestionType
    why_needed: str
    blocking_level: BlockingLevel
    suggested_answers: list[str] | None = None
    target_object_ids: list[str] | None = None
    oracle_answer: str | None = None


class ClarificationArtifact(StrictModel):
    run_id: Annotated[str, StringConstraints(pattern=r"^run_[a-zA-Z0-9_]+$")]
    questions: list[ClarificationQuestion] = Field(max_length=5)

    def validate_schema(self) -> None:
        validate_with_json_schema(dump_model_for_schema(self), "clarification.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "ClarificationArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
