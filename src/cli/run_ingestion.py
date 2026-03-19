from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import typer

from src.config.settings import Settings
from src.ingest.chunk import chunk_sources
from src.ingest.loader import load_sources
from src.ingest.manifest import load_source_manifest
from src.ingest.normalize import normalize_sources
from src.models.trace import IngestionRun, TraceArtifact


app = typer.Typer(add_completion=False)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def run_ingestion(source_pack: str | Path, out_dir: str | Path, now_fn=utc_now) -> Path:
    source_pack_path = Path(source_pack)
    output_dir = Path(out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    started_at = now_fn()
    manifest = load_source_manifest(source_pack_path / "source_manifest.yaml")
    loaded_sources = load_sources(source_pack_path, manifest)
    normalized_sources = normalize_sources(loaded_sources)
    chunks = chunk_sources(normalized_sources)
    ended_at = now_fn()

    normalized_chunks_path = output_dir / "normalized_chunks.jsonl"
    ingestion_run_path = output_dir / "ingestion_run.json"
    trace_path = output_dir / "trace.json"

    with normalized_chunks_path.open("w", encoding="utf-8") as handle:
        for chunk in chunks:
            handle.write(json.dumps(chunk.model_dump(), ensure_ascii=True))
            handle.write("\n")

    run_record = IngestionRun.model_validate_and_schema(
        {
            "run_id": output_dir.name,
            "domain_id": manifest.domain_id,
            "source_pack_id": manifest.source_pack_id,
            "model_config": {"main_model": Settings().model_name},
            "started_at": started_at.isoformat(),
            "ended_at": ended_at.isoformat(),
            "input_manifest": [str(source_pack_path / "source_manifest.yaml")],
            "output_manifest": [normalized_chunks_path.name, ingestion_run_path.name, trace_path.name],
            "status": "completed",
            "summary_metrics": {
                "source_count": len(normalized_sources),
                "chunk_count": len(chunks),
            },
        }
    )
    ingestion_run_path.write_text(json.dumps(run_record.model_dump(), indent=2), encoding="utf-8")

    trace_record = TraceArtifact.model_validate_and_schema(
        {
            "run_id": output_dir.name,
            "stages": [
                {
                    "stage": "ingest",
                    "started_at": started_at.isoformat(),
                    "ended_at": ended_at.isoformat(),
                    "inputs": [str(source_pack_path / "source_manifest.yaml")],
                    "outputs": [normalized_chunks_path.name, ingestion_run_path.name],
                    "warnings": [],
                    "metrics": {
                        "source_count": len(normalized_sources),
                        "chunk_count": len(chunks),
                    },
                }
            ],
        }
    )
    trace_path.write_text(json.dumps(trace_record.model_dump(), indent=2), encoding="utf-8")
    return output_dir


@app.command()
def main(source_pack: Path = typer.Option(..., "--source-pack"), out: Path = typer.Option(..., "--out")) -> None:
    run_ingestion(source_pack=source_pack, out_dir=out)


if __name__ == "__main__":
    app()
