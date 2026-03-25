from __future__ import annotations

from src.models.enums import GraphObjectType


CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


def apply_oracle_confidence_mark(
    graph_payload: dict,
    object_id: str,
    *,
    confidence: str = "high",
    note: str | None = None,
    scope_validated: bool = False,
    specific_update: bool = False,
    deterministically_accepted: bool = False,
) -> dict[str, object]:
    if not (scope_validated and specific_update and deterministically_accepted):
        raise ValueError(
            "oracle_confirmed confidence marks require an in-scope, specific, deterministically accepted update."
        )
    object_type = _object_type_for_id(object_id)
    marks = graph_payload["confidence_marks"]
    before = None
    for mark in marks:
        if mark["object_id"] != object_id:
            continue
        before = dict(mark)
        existing_confidence = mark["confidence"]
        if CONFIDENCE_RANK[confidence] > CONFIDENCE_RANK[existing_confidence]:
            mark["confidence"] = confidence
        reason_codes = set(mark["reason_codes"])
        reason_codes.add("oracle_confirmed")
        mark["reason_codes"] = sorted(reason_codes)
        if note:
            mark["notes"] = note
        return {
            "action": "updated",
            "before": before,
            "after": dict(mark),
        }

    new_mark = {
        "object_type": object_type,
        "object_id": object_id,
        "confidence": confidence,
        "reason_codes": ["oracle_confirmed"],
    }
    if note:
        new_mark["notes"] = note
    marks.append(new_mark)
    return {
        "action": "added",
        "before": None,
        "after": dict(new_mark),
    }


def _object_type_for_id(object_id: str) -> str:
    if object_id.startswith("sql_"):
        return GraphObjectType.SKILL_NODE.value
    if object_id.startswith("edge_"):
        return GraphObjectType.PREREQUISITE_EDGE.value
    if object_id.startswith("obj_"):
        return GraphObjectType.LEARNING_OBJECTIVE.value
    if object_id.startswith("mc_"):
        return GraphObjectType.MISCONCEPTION.value
    if object_id.startswith("ev_"):
        return GraphObjectType.MASTERY_EVIDENCE.value
    if object_id.startswith("asset_"):
        return GraphObjectType.LEARNING_ASSET.value
    raise ValueError(f"Unsupported object id for oracle confidence mark: {object_id}")
