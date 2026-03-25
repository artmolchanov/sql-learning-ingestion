from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.models.graph import GraphArtifact


ALLOWED_HIGH_CONFIDENCE_REASON_CODES = {"direct_source_support", "oracle_confirmed"}
RECONCILIATION_MODES = {"strict_block", "safe_demote"}


def reconcile_graph_confidence(graph: GraphArtifact, *, mode: str = "strict_block") -> tuple[GraphArtifact, dict[str, Any]]:
    if mode not in RECONCILIATION_MODES:
        raise ValueError(f"Unsupported reconciliation mode: {mode}")

    graph_payload = graph.model_dump()
    confidence_marks_by_object = _confidence_marks_by_object(graph_payload.get("confidence_marks", []))

    supported_items: list[dict[str, Any]] = []
    unsupported_items: list[dict[str, Any]] = []
    demoted_ids: list[str] = []

    for object_type, collection_name, id_key in (
        ("skill", "skill_nodes", "skill_id"),
        ("prerequisite_edge", "prerequisite_edges", "edge_id"),
        ("misconception", "misconceptions", "misconception_id"),
    ):
        for item in graph_payload[collection_name]:
            if item.get("confidence") != "high":
                continue
            object_id = item[id_key]
            all_marks = confidence_marks_by_object.get(object_id, [])
            qualifying_marks = [
                mark
                for mark in all_marks
                if any(code in ALLOWED_HIGH_CONFIDENCE_REASON_CODES for code in mark.get("reason_codes", []))
            ]
            entry = {
                "object_type": object_type,
                "object_id": object_id,
                "current_confidence": item["confidence"],
                "source_refs_present": bool(item.get("source_refs")),
                "confidence_marks": all_marks,
                "qualifying_confidence_marks": qualifying_marks,
                "why_classified_as_unsupported": (
                    "High confidence requires direct source_refs or a qualifying confidence mark "
                    "with direct_source_support or oracle_confirmed."
                ),
            }
            if item.get("source_refs") or qualifying_marks:
                entry["result"] = "supported"
                supported_items.append(entry)
                continue

            if mode == "safe_demote":
                item["confidence"] = "medium"
                demoted_ids.append(object_id)
                entry["result"] = "demoted_to_medium"
                entry["effective_confidence"] = "medium"
            else:
                entry["result"] = "preserved_as_blocker"
                entry["effective_confidence"] = "high"
            unsupported_items.append(entry)

    reconciled_graph = GraphArtifact.model_validate_and_schema(graph_payload)
    report = {
        "mode": mode,
        "unsupported_high_confidence_count": len(unsupported_items),
        "supported_high_confidence_count": len(supported_items),
        "unsupported_high_confidence_value": (
            len(unsupported_items) / (len(unsupported_items) + len(supported_items))
            if (unsupported_items or supported_items)
            else 0.0
        ),
        "effective_unsupported_high_confidence_count": (
            len(unsupported_items) if mode == "strict_block" else 0
        ),
        "effective_supported_high_confidence_count": (
            len(supported_items) if mode == "strict_block" else len(supported_items)
        ),
        "demoted_object_ids": sorted(demoted_ids),
        "supported_items": supported_items,
        "unsupported_items": unsupported_items,
        "effective_graph_changed": bool(demoted_ids),
        "effective_graph_mode": "reconciled" if demoted_ids else "original",
    }
    return reconciled_graph, report


def write_confidence_reconciliation_artifacts(
    run_dir: str | Path,
    report: dict[str, Any],
) -> dict[str, str]:
    run_path = Path(run_dir)
    json_path = run_path / "confidence_reconciliation.json"
    md_path = run_path / "confidence_reconciliation.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_path.write_text(render_confidence_reconciliation_markdown(report), encoding="utf-8")
    return {"json_path": json_path.name, "markdown_path": md_path.name}


def render_confidence_reconciliation_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Confidence Reconciliation",
        "",
        f"- Mode: `{report['mode']}`",
        f"- Unsupported high-confidence count: `{report['unsupported_high_confidence_count']}`",
        f"- Supported high-confidence count: `{report['supported_high_confidence_count']}`",
        f"- Unsupported high-confidence value: `{report['unsupported_high_confidence_value']:.3f}`",
        "",
        "## Unsupported Items",
        "",
    ]
    if not report["unsupported_items"]:
        lines.append("- none")
    else:
        for item in report["unsupported_items"]:
            lines.extend(
                [
                    f"- `{item['object_type']}:{item['object_id']}` -> `{item['result']}`",
                    f"  confidence after reconciliation: `{item['effective_confidence']}`",
                ]
            )
    lines.append("")
    return "\n".join(lines)


def _confidence_marks_by_object(confidence_marks: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    mapping: dict[str, list[dict[str, Any]]] = {}
    for mark in confidence_marks:
        mapping.setdefault(mark["object_id"], []).append(mark)
    return mapping
