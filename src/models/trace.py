from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.models.common import StrictModel, validate_with_json_schema
from src.models.enums import RunStatus, StageName
from src.models.graph import DomainId


class StageTrace(StrictModel):
    stage: StageName
    started_at: datetime
    ended_at: datetime
    inputs: list[str]
    outputs: list[str]
    warnings: list[str] | None = None
    metrics: dict[str, float | int | str | bool] | None = None


class TraceArtifact(StrictModel):
    run_id: Annotated[str, StringConstraints(pattern=r"^run_[a-zA-Z0-9_]+$")]
    stages: list[StageTrace] = Field(min_length=1)

    def validate_schema(self) -> None:
        validate_with_json_schema(self.model_dump(), "trace.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "TraceArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model


class ModelConfig(StrictModel):
    main_model: str
    critic_model: str | None = None
    temperature: float | None = None


class IngestionRun(StrictModel):
    run_id: Annotated[str, StringConstraints(pattern=r"^run_[a-zA-Z0-9_]+$")]
    domain_id: DomainId
    source_pack_id: DomainId
    # Pydantic reserves `model_config`, so the schema field must stay aliased internally.
    model_settings: ModelConfig = Field(alias="model_config")
    started_at: datetime
    ended_at: datetime
    input_manifest: list[str]
    output_manifest: list[str]
    status: RunStatus
    parent_run_id: str | None = None
    clarification_round_count: int | None = Field(default=None, ge=0)
    summary_metrics: dict[str, float | int | str | bool] | None = None
    notes: str | None = None

    def validate_schema(self) -> None:
        validate_with_json_schema(self.model_dump(), "run.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "IngestionRun":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
