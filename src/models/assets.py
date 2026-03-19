from __future__ import annotations

from typing import Any

from pydantic import Field

from src.models.common import StrictModel, dump_model_for_schema, validate_with_json_schema
from src.models.enums import AssetType, Confidence, DifficultyLevel, ReviewStatus, SourceOrigin
from src.models.graph import AssetId, DomainId, MisconceptionId, ObjectiveId, SkillId


class LearningAsset(StrictModel):
    asset_id: AssetId
    asset_type: AssetType
    title: str
    skill_ids: list[SkillId] = Field(min_length=1)
    objective_ids: list[ObjectiveId] = Field(min_length=1)
    body: str
    source_origin: SourceOrigin
    status: ReviewStatus
    difficulty: DifficultyLevel | None = None
    prereq_skill_ids: list[str] | None = None
    misconception_ids: list[MisconceptionId] | None = None
    quality_notes: str | None = None
    confidence: Confidence | None = None


class AssetsArtifact(StrictModel):
    domain_id: DomainId
    version: str
    assets: list[LearningAsset]

    def validate_schema(self) -> None:
        validate_with_json_schema(dump_model_for_schema(self), "assets.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "AssetsArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
