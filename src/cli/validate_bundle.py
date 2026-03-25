from __future__ import annotations

import json
from pathlib import Path

import typer

from src.export.bundle import build_export_bundle
from src.export.summary import build_release_checklist


app = typer.Typer(add_completion=False)


def validate_bundle(
    run_dir: str | Path,
    *,
    required_items_path: str | Path | None = None,
    thresholds_path: str | Path | None = None,
    reconciliation_mode: str = "strict_block",
) -> dict:
    run_path = Path(run_dir)
    try:
        build_export_bundle(
            run_path,
            required_items_path=required_items_path,
            thresholds_path=thresholds_path,
            reconciliation_mode=reconciliation_mode,
        )
    except Exception:
        pass

    checklist = build_release_checklist(
        run_path,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode=reconciliation_mode,
    )
    checklist_path = run_path / "release_checklist.json"
    checklist_path.write_text(json.dumps(checklist, indent=2), encoding="utf-8")
    return checklist


@app.command()
def main(
    run_dir: Path = typer.Option(..., "--run-dir"),
    required_items_path: Path | None = typer.Option(None, "--required-items-path"),
    thresholds_path: Path | None = typer.Option(None, "--thresholds-path"),
    reconciliation_mode: str = typer.Option("strict_block", "--reconciliation-mode"),
) -> None:
    checklist = validate_bundle(
        run_dir,
        required_items_path=required_items_path,
        thresholds_path=thresholds_path,
        reconciliation_mode=reconciliation_mode,
    )
    exit_code = 0
    if not checklist["bundle_valid"]:
        exit_code = 2
    elif not checklist["launchable"]:
        exit_code = 1
    typer.echo(
        json.dumps(
            {
                "bundle_valid": checklist["bundle_valid"],
                "launchable": checklist["launchable"],
                "gate_status": checklist["gate_status"],
                "gate_missing_checks": checklist["gate_missing_checks"],
                "reconciliation_mode": reconciliation_mode,
                "note": (
                    "launchable=false indicates final-stage blockers and does not necessarily imply bundle corruption."
                ),
            },
            indent=2,
        )
    )
    if exit_code:
        raise typer.Exit(code=exit_code)


if __name__ == "__main__":
    app()
