from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.config.loader import load_yaml_mapping
from src.models.common import StrictModel, validate_with_json_schema


SourcePackId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]+$")]
SourceRole = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^(expert_notes|lesson_outline|lesson_slides|exercise_sheet|glossary|"
            r"schema_note|ablation_plan|oracle_hidden)$"
        )
    ),
]
SourceFileType = Annotated[
    str,
    StringConstraints(pattern=r"^(markdown|pdf_text|notes|exercises|glossary|schema|yaml)$"),
]
QualityLevel = Annotated[str, StringConstraints(pattern=r"^(high|medium|low)$")]

CONTENT_SOURCE_ROLES = {
    "expert_notes",
    "lesson_outline",
    "lesson_slides",
    "exercise_sheet",
    "glossary",
    "schema_note",
}


class SourceRecord(StrictModel):
    source_id: SourcePackId
    path: str = Field(min_length=1)
    file_type: SourceFileType
    role: SourceRole
    notes: str | None = None
    expected_quality: QualityLevel | None = None

    def resolved_path(self, source_pack_dir: str | Path) -> Path:
        return Path(source_pack_dir) / self.path


class SourceManifest(StrictModel):
    source_pack_id: SourcePackId
    domain_id: SourcePackId
    sources: list[SourceRecord] = Field(min_length=1)

    def validate_schema(self) -> None:
        validate_with_json_schema(self.model_dump(), "source-manifest.schema.json")

    def content_sources(self) -> list[SourceRecord]:
        return [source for source in self.sources if source.role in CONTENT_SOURCE_ROLES]


def load_source_manifest(path: str | Path) -> SourceManifest:
    manifest_path = Path(path)
    payload = load_yaml_mapping(manifest_path)
    validate_with_json_schema(payload, "source-manifest.schema.json")
    manifest = SourceManifest.model_validate(payload)
    _validate_manifest_paths(manifest, manifest_path.parent)
    return manifest


def _validate_manifest_paths(manifest: SourceManifest, source_pack_dir: Path) -> None:
    seen_source_ids: set[str] = set()
    for source in manifest.sources:
        if source.source_id in seen_source_ids:
            raise ValueError(f"Duplicate source_id in manifest: {source.source_id}")
        seen_source_ids.add(source.source_id)

        resolved_path = source.resolved_path(source_pack_dir)
        if not resolved_path.exists():
            raise FileNotFoundError(f"Manifest references missing source file: {resolved_path}")
        if not resolved_path.is_file():
            raise ValueError(f"Manifest source path is not a file: {resolved_path}")
