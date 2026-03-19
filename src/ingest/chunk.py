from __future__ import annotations

from src.graph.ids import make_stable_id
from src.ingest.normalize import NormalizedSource
from src.models.common import StrictModel


DEFAULT_MAX_CHARS = 800


class NormalizedChunk(StrictModel):
    chunk_id: str
    source_id: str
    source_path: str
    source_type: str
    source_role: str
    chunk_index: int
    normalized_text: str


def chunk_sources(sources: list[NormalizedSource], max_chars: int = DEFAULT_MAX_CHARS) -> list[NormalizedChunk]:
    chunks: list[NormalizedChunk] = []
    for source in sources:
        chunks.extend(chunk_source(source, max_chars=max_chars))
    return chunks


def chunk_source(source: NormalizedSource, max_chars: int = DEFAULT_MAX_CHARS) -> list[NormalizedChunk]:
    paragraphs = [part.strip() for part in source.normalized_text.split("\n\n") if part.strip()]
    if not paragraphs:
        paragraphs = [""]

    chunk_texts: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        candidate = paragraph if not buffer else f"{buffer}\n\n{paragraph}"
        if buffer and len(candidate) > max_chars:
            chunk_texts.append(buffer)
            buffer = paragraph
            continue
        if len(paragraph) > max_chars:
            if buffer:
                chunk_texts.append(buffer)
                buffer = ""
            chunk_texts.extend(_split_long_text(paragraph, max_chars))
            continue
        buffer = candidate

    if buffer or not chunk_texts:
        chunk_texts.append(buffer)

    return [
        NormalizedChunk(
            chunk_id=make_stable_id("chunk", f"{source.source_id}_{index:04d}"),
            source_id=source.source_id,
            source_path=source.source_path,
            source_type=source.source_type,
            source_role=source.source_role,
            chunk_index=index,
            normalized_text=text,
        )
        for index, text in enumerate(chunk_texts)
    ]


def _split_long_text(text: str, max_chars: int) -> list[str]:
    segments: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            split_at = text.rfind(" ", start, end)
            if split_at > start:
                end = split_at
        segment = text[start:end].strip()
        if segment:
            segments.append(segment)
        start = end if end > start else start + max_chars
        while start < len(text) and text[start] == " ":
            start += 1
    return segments or [text[:max_chars].strip()]
