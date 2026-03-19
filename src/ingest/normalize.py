from __future__ import annotations

import re

from src.ingest.loader import LoadedSource
from src.models.common import StrictModel


MULTI_BLANK_LINES_RE = re.compile(r"\n{3,}")


class NormalizedSource(StrictModel):
    source_id: str
    source_path: str
    source_type: str
    source_role: str
    expected_quality: str | None = None
    normalized_text: str


def normalize_sources(sources: list[LoadedSource]) -> list[NormalizedSource]:
    return [normalize_source(source) for source in sources]


def normalize_source(source: LoadedSource) -> NormalizedSource:
    normalized_text = normalize_text(source.raw_text)
    return NormalizedSource(
        source_id=source.source_id,
        source_path=source.source_path,
        source_type=source.source_type,
        source_role=source.source_role,
        expected_quality=source.expected_quality,
        normalized_text=normalized_text,
    )


def normalize_text(raw_text: str) -> str:
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("\ufeff", "")
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines).strip()
    return MULTI_BLANK_LINES_RE.sub("\n\n", text)
