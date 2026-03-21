from __future__ import annotations

import json
from pathlib import Path

import typer

from src.export.bundle import build_export_bundle
from src.export.summary import build_release_checklist, export_completeness_score


app = typer.Typer(add_completion=False)


def validate_bundle(run_dir: str | Path) -> dict:
    run_path = Path(run_dir)
    try:
        build_export_bundle(run_path)
    except Exception:
        pass

    checklist = build_release_checklist(
        run_path,
        export_completeness_score=export_completeness_score(run_path),
    )
    checklist_path = run_path / "release_checklist.json"
    checklist_path.write_text(json.dumps(checklist, indent=2), encoding="utf-8")
    return checklist


@app.command()
def main(run_dir: Path = typer.Option(..., "--run-dir")) -> None:
    checklist = validate_bundle(run_dir)
    typer.echo(
        json.dumps(
            {
                "bundle_valid": checklist["bundle_valid"],
                "launchable": checklist["launchable"],
                "note": (
                    "launchable=false indicates final-stage blockers and does not necessarily imply bundle corruption."
                ),
            },
            indent=2,
        )
    )
    if not checklist["bundle_valid"] or not checklist["launchable"]:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
