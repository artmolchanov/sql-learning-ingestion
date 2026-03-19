from __future__ import annotations

from pathlib import Path

from pydantic import Field

from src.ingest.manifest import SourceManifest, SourceRecord
from src.models.common import StrictModel


class LoadedSource(StrictModel):
    source_id: str
    source_path: str
    source_type: str
    source_role: str
    expected_quality: str | None = None
    raw_text: str


def load_sources(source_pack_dir: str | Path, manifest: SourceManifest) -> list[LoadedSource]:
    base_dir = Path(source_pack_dir)
    loaded_sources: list[LoadedSource] = []
    for source in manifest.content_sources():
        loaded_sources.append(load_source_file(base_dir, source))
    return loaded_sources


def load_source_file(source_pack_dir: str | Path, source: SourceRecord) -> LoadedSource:
    source_path = source.resolved_path(source_pack_dir)
    raw_text = source_path.read_text(encoding="utf-8")
    return LoadedSource(
        source_id=source.source_id,
        source_path=source.path,
        source_type=source.file_type,
        source_role=source.role,
        expected_quality=source.expected_quality,
        raw_text=raw_text,
    )
