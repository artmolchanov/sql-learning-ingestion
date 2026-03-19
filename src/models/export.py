from __future__ import annotations

from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.models.common import StrictModel, dump_model_for_schema, validate_with_json_schema
from src.models.graph import DomainId


class ExportSummary(StrictModel):
    skill_count: int = Field(ge=0)
    edge_count: int = Field(ge=0)
    core_skill_asset_coverage: float = Field(ge=0.0, le=1.0)
    open_blocking_issues: int = Field(ge=0)


class ExportArtifact(StrictModel):
    export_id: Annotated[str, StringConstraints(pattern=r"^export_[a-zA-Z0-9_]+$")]
    domain_id: DomainId
    graph_file: str
    asset_file: str
    profiles_file: str
    issues_file: str
    trace_file: str
    summary: ExportSummary

    def validate_schema(self) -> None:
        validate_with_json_schema(dump_model_for_schema(self), "export.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "ExportArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
