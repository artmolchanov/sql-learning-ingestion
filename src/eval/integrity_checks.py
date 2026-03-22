from __future__ import annotations

from pathlib import Path

from src.export.summary import export_completeness_score
from src.graph.integrity import check_referential_integrity, detect_prerequisite_cycles
from src.models.assets import AssetsArtifact
from src.models.enums import RelationType
from src.models.graph import GraphArtifact


STRUCTURAL_SUBCHECK_ORDER = (
    "schema_valid",
    "referential_integrity",
    "legal_edge_types",
    "no_illegal_prerequisite_cycles",
    "export_completeness",
)


def evaluate_structural_integrity(
    *,
    run_dir: str | Path,
    graph: GraphArtifact | None,
    assets: AssetsArtifact | None,
    schema_valid: bool,
    export_completeness_threshold: float,
) -> dict:
    run_path = Path(run_dir)
    export_score = export_completeness_score(run_path)
    subchecks: dict[str, dict] = {
        "schema_valid": {
            "passed": schema_valid if graph is not None and assets is not None else None,
            "available": graph is not None and assets is not None,
            "notes": None if graph is not None and assets is not None else "Final artifacts could not be loaded.",
        },
        "referential_integrity": {
            "passed": None,
            "available": graph is not None and assets is not None,
            "notes": None,
        },
        "legal_edge_types": {
            "passed": None,
            "available": graph is not None,
            "notes": None,
        },
        "no_illegal_prerequisite_cycles": {
            "passed": None,
            "available": graph is not None,
            "notes": None,
        },
        "export_completeness": {
            "passed": export_score >= export_completeness_threshold,
            "available": True,
            "value": export_score,
            "threshold": export_completeness_threshold,
            "notes": None,
        },
    }

    if graph is not None and assets is not None:
        referential_issues = check_referential_integrity(graph, assets)
        cycle_issues = detect_prerequisite_cycles(graph)
        illegal_edges = [
            edge.edge_id
            for edge in graph.prerequisite_edges
            if edge.relation_type not in {member.value for member in RelationType}
        ]
        subchecks["referential_integrity"].update(
            {"passed": not referential_issues, "issues": [issue.code for issue in referential_issues]}
        )
        subchecks["legal_edge_types"].update(
            {"passed": not illegal_edges, "illegal_edge_ids": illegal_edges}
        )
        subchecks["no_illegal_prerequisite_cycles"].update(
            {"passed": not cycle_issues, "issues": [issue.code for issue in cycle_issues]}
        )

    available_count = len([name for name in STRUCTURAL_SUBCHECK_ORDER if subchecks[name]["available"]])
    passed_count = len(
        [name for name in STRUCTURAL_SUBCHECK_ORDER if subchecks[name]["available"] and subchecks[name]["passed"]]
    )
    failed_checks = sorted(
        name for name in STRUCTURAL_SUBCHECK_ORDER if subchecks[name]["available"] and not subchecks[name]["passed"]
    )
    unavailable_checks = sorted(
        name for name in STRUCTURAL_SUBCHECK_ORDER if not subchecks[name]["available"]
    )
    pass_rate = (passed_count / available_count) if available_count else None

    return {
        "value": pass_rate,
        "status": "measured" if available_count else "unavailable",
        "notes": None if available_count else "Structural integrity subchecks are unavailable.",
        "subchecks": subchecks,
        "available_check_count": available_count,
        "passed_check_count": passed_count,
        "failed_checks": failed_checks,
        "unavailable_checks": unavailable_checks,
        "fully_available": not unavailable_checks,
    }
