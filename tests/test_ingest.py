from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from typer.testing import CliRunner

from src.cli.run_ingestion import app, run_ingestion
from src.ingest.chunk import chunk_sources
from src.ingest.loader import load_sources
from src.ingest.manifest import load_source_manifest
from src.ingest.normalize import normalize_sources, normalize_text
from src.models.trace import IngestionRun, TraceArtifact


RUNNER = CliRunner()


def create_source_pack(tmp_path: Path) -> Path:
    source_pack = tmp_path / "source_pack"
    source_pack.mkdir()
    (source_pack / "source_manifest.yaml").write_text(
        "\n".join(
            [
                "source_pack_id: test_pack_v0",
                "domain_id: sql_single_table_v0",
                "sources:",
                "  - source_id: notes_src",
                "    path: notes.md",
                "    file_type: markdown",
                "    role: expert_notes",
                "    expected_quality: high",
                "  - source_id: slides_src",
                "    path: slides.txt",
                "    file_type: pdf_text",
                "    role: lesson_slides",
                "    expected_quality: medium",
                "  - source_id: oracle_hidden",
                "    path: oracle_hidden.yaml",
                "    file_type: yaml",
                "    role: oracle_hidden",
                "    expected_quality: high",
            ]
        ),
        encoding="utf-8",
    )
    (source_pack / "notes.md").write_text("Intro\r\n\r\nSELECT *   \r\nFROM employees\r\n", encoding="utf-8")
    (source_pack / "slides.txt").write_text(
        "Line one\n\n\nLine two with  extra spacing\n\nParagraph three", encoding="utf-8"
    )
    (source_pack / "oracle_hidden.yaml").write_text("secret: true\n", encoding="utf-8")
    return source_pack


def fixed_now() -> datetime:
    return datetime(2026, 3, 20, 10, 0, 0, tzinfo=timezone.utc)


def test_manifest_loading_validates_and_resolves_paths(tmp_path: Path) -> None:
    source_pack = create_source_pack(tmp_path)
    manifest = load_source_manifest(source_pack / "source_manifest.yaml")
    assert manifest.source_pack_id == "test_pack_v0"
    assert [source.source_id for source in manifest.content_sources()] == ["notes_src", "slides_src"]


def test_normalization_is_deterministic() -> None:
    normalized = normalize_text("A\r\n\r\n\r\nB  \r\n\tC\r\n")
    assert normalized == "A\n\nB\n\tC"


def test_chunking_is_deterministic_and_preserves_provenance(tmp_path: Path) -> None:
    source_pack = create_source_pack(tmp_path)
    manifest = load_source_manifest(source_pack / "source_manifest.yaml")
    normalized_sources = normalize_sources(load_sources(source_pack, manifest))
    chunks = chunk_sources(normalized_sources, max_chars=40)

    assert [chunk.chunk_id for chunk in chunks] == [
        "chunk_notes_src_0000",
        "chunk_slides_src_0000",
        "chunk_slides_src_0001",
    ]
    assert chunks[0].source_path == "notes.md"
    assert chunks[0].source_type == "markdown"
    assert chunks[0].source_role == "expert_notes"
    assert chunks[0].normalized_text == "Intro\n\nSELECT *\nFROM employees"


def test_run_ingestion_writes_expected_artifacts(tmp_path: Path) -> None:
    source_pack = create_source_pack(tmp_path)
    out_dir = tmp_path / "run_0001"

    run_ingestion(source_pack=source_pack, out_dir=out_dir, now_fn=fixed_now)

    normalized_chunks_path = out_dir / "normalized_chunks.jsonl"
    ingestion_run_path = out_dir / "ingestion_run.json"
    trace_path = out_dir / "trace.json"

    assert normalized_chunks_path.exists()
    assert ingestion_run_path.exists()
    assert trace_path.exists()

    chunk_rows = [json.loads(line) for line in normalized_chunks_path.read_text(encoding="utf-8").splitlines()]
    assert len(chunk_rows) == 2
    assert chunk_rows[0]["chunk_id"] == "chunk_notes_src_0000"
    assert "oracle_hidden" not in {row["source_id"] for row in chunk_rows}

    run_record = IngestionRun.model_validate(json.loads(ingestion_run_path.read_text(encoding="utf-8")))
    trace_record = TraceArtifact.model_validate(json.loads(trace_path.read_text(encoding="utf-8")))
    assert run_record.run_id == "run_0001"
    assert run_record.summary_metrics == {"source_count": 2, "chunk_count": 2}
    assert trace_record.stages[0].stage == "ingest"
    assert "warnings" in trace_record.model_dump()["stages"][0]
    assert isinstance(trace_record.model_dump()["stages"][0]["warnings"], list)


def test_run_ingestion_cli_creates_artifacts(tmp_path: Path) -> None:
    source_pack = create_source_pack(tmp_path)
    out_dir = tmp_path / "run_cli"

    result = RUNNER.invoke(app, ["--source-pack", str(source_pack), "--out", str(out_dir)])

    assert result.exit_code == 0, result.stdout
    assert (out_dir / "normalized_chunks.jsonl").exists()
