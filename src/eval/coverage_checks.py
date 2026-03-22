from __future__ import annotations

from src.graph.ids import normalize_id_fragment
from src.models.graph import GraphArtifact


def evaluate_required_coverage(graph: GraphArtifact | None, required_items: dict | None) -> dict:
    if graph is None:
        return {
            "score": None,
            "status": "unavailable",
            "notes": "Final graph is unavailable, so required coverage cannot be measured.",
            "covered_count": 0,
            "total_count": 0,
            "missing_slots": [],
            "details": {},
        }
    if required_items is None:
        return {
            "score": None,
            "status": "unavailable",
            "notes": "Required coverage registry is unavailable.",
            "covered_count": 0,
            "total_count": 0,
            "missing_slots": [],
            "details": {},
        }

    objective_details = _check_required_objectives(graph, required_items["required_objective_slots"])
    misconception_details = _check_required_misconceptions(
        graph, required_items["required_misconception_families"]
    )
    evidence_details = _check_required_evidence(graph, required_items["required_mastery_evidence_slots"])

    all_details = objective_details + misconception_details + evidence_details
    covered_count = len([item for item in all_details if item["covered"]])
    total_count = len(all_details)
    score = (covered_count / total_count) if total_count else None
    missing_slots = [item["slot_id"] for item in all_details if not item["covered"]]

    return {
        "score": score,
        "status": "measured",
        "notes": None,
        "covered_count": covered_count,
        "total_count": total_count,
        "missing_slots": missing_slots,
        "details": {
            "required_objective_slots": objective_details,
            "required_misconception_families": misconception_details,
            "required_mastery_evidence_slots": evidence_details,
        },
    }


def _check_required_objectives(graph: GraphArtifact, slots: list[dict]) -> list[dict]:
    objective_ids_by_skill: dict[str, list[str]] = {}
    for objective in graph.learning_objectives:
        objective_ids_by_skill.setdefault(objective.skill_id, []).append(objective.objective_id)

    details: list[dict] = []
    for slot in slots:
        matched_objective_ids = sorted(objective_ids_by_skill.get(slot["skill_id"], []))
        details.append(
            {
                "slot_id": slot["slot_id"],
                "skill_id": slot["skill_id"],
                "covered": bool(matched_objective_ids),
                "matched_objective_ids": matched_objective_ids,
            }
        )
    return details


def _check_required_misconceptions(graph: GraphArtifact, families: list[dict]) -> list[dict]:
    misconceptions_by_skill: dict[str, list[dict]] = {}
    for misconception in graph.misconceptions:
        searchable_text = normalize_id_fragment(f"{misconception.label} {misconception.description}")
        misconceptions_by_skill.setdefault(misconception.skill_id, []).append(
            {
                "misconception_id": misconception.misconception_id,
                "searchable_text": searchable_text,
            }
        )

    details: list[dict] = []
    for family in families:
        matched_misconception_id = None
        matched_marker = None
        normalized_markers = [normalize_id_fragment(marker) for marker in family["label_markers"]]
        for misconception in misconceptions_by_skill.get(family["skill_id"], []):
            for marker in normalized_markers:
                if marker and marker in misconception["searchable_text"]:
                    matched_misconception_id = misconception["misconception_id"]
                    matched_marker = marker
                    break
            if matched_misconception_id is not None:
                break
        details.append(
            {
                "slot_id": family["family_id"],
                "skill_id": family["skill_id"],
                "covered": matched_misconception_id is not None,
                "matched_misconception_id": matched_misconception_id,
                "matched_marker": matched_marker,
                "candidate_markers": normalized_markers,
            }
        )
    return details


def _check_required_evidence(graph: GraphArtifact, slots: list[dict]) -> list[dict]:
    evidence_by_skill: dict[str, list[dict]] = {}
    for evidence in graph.mastery_evidence:
        evidence_by_skill.setdefault(evidence.skill_id, []).append(
            {"evidence_id": evidence.evidence_id, "evidence_type": evidence.evidence_type}
        )

    details: list[dict] = []
    for slot in slots:
        requested_type = slot.get("evidence_type")
        matched_evidence_ids = sorted(
            item["evidence_id"]
            for item in evidence_by_skill.get(slot["skill_id"], [])
            if requested_type is None or item["evidence_type"] == requested_type
        )
        details.append(
            {
                "slot_id": slot["slot_id"],
                "skill_id": slot["skill_id"],
                "requested_evidence_type": requested_type,
                "covered": bool(matched_evidence_ids),
                "matched_evidence_ids": matched_evidence_ids,
            }
        )
    return details
