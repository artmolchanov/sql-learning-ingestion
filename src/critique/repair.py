from __future__ import annotations

from src.graph.ids import make_stable_id
from src.graph.integrity import check_coverage, check_referential_integrity
from src.models.assets import AssetsArtifact, LearningAsset
from src.models.critique import CritiqueArtifact
from src.models.graph import GraphArtifact, GraphConfidence, SkillNode


def apply_safe_repairs(
    graph: GraphArtifact, assets: AssetsArtifact, critique: CritiqueArtifact
) -> tuple[GraphArtifact, AssetsArtifact, CritiqueArtifact, list[dict[str, object]]]:
    graph_payload = graph.model_dump()
    assets_payload = assets.model_dump()
    issues_payload = critique.model_dump()
    repair_log: list[dict[str, object]] = []

    repair_log.extend(_repair_skill_links(graph_payload, assets_payload, issues_payload["issues"]))
    repair_log.extend(_repair_low_confidence_marks(graph_payload, issues_payload["issues"]))
    repair_log.extend(_repair_objective_asset_gaps(graph_payload, assets_payload, issues_payload["issues"]))
    repair_log.extend(_repair_misconception_gaps(graph_payload, assets_payload, issues_payload["issues"]))

    repaired_graph = GraphArtifact.model_validate_and_schema(graph_payload)
    repaired_assets = AssetsArtifact.model_validate_and_schema(assets_payload)
    repaired_critique = _update_issue_statuses(
        critique_payload=issues_payload,
        graph=repaired_graph,
        assets=repaired_assets,
    )
    return repaired_graph, repaired_assets, repaired_critique, repair_log


def _repair_skill_links(graph_payload: dict, assets_payload: dict, issues: list[dict]) -> list[dict[str, object]]:
    logs: list[dict[str, object]] = []
    objective_ids_by_skill: dict[str, list[str]] = {}
    asset_ids_by_skill: dict[str, list[str]] = {}
    misconception_ids_by_skill: dict[str, list[str]] = {}
    for objective in graph_payload["learning_objectives"]:
        objective_ids_by_skill.setdefault(objective["skill_id"], []).append(objective["objective_id"])
    for misconception in graph_payload["misconceptions"]:
        misconception_ids_by_skill.setdefault(misconception["skill_id"], []).append(misconception["misconception_id"])
    for asset in assets_payload["assets"]:
        for skill_id in asset["skill_ids"]:
            asset_ids_by_skill.setdefault(skill_id, []).append(asset["asset_id"])

    scoped_issues = [
        issue
        for issue in issues
        if issue["issue_type"] == "graph_integrity"
        and set(issue.get("evidence") or []) & {"missing_objective_ref", "missing_asset_ref", "missing_misconception_ref"}
    ]

    for issue in scoped_issues:
        skill_id = issue["target_object_ids"][0]
        skill = next((item for item in graph_payload["skill_nodes"] if item["skill_id"] == skill_id), None)
        if skill is None:
            logs.append(
                _log_entry(
                    action="sync_skill_refs",
                    status="skipped",
                    issue_id=issue["issue_id"],
                    rule_name="sync_skill_refs_from_current_links",
                    reason=f"Target skill {skill_id} was not found.",
                    target_object_ids=[skill_id],
                    changed_object_ids=[],
                    before=None,
                    after=None,
                    summary=f"Skipped skill ref synchronization for missing skill {skill_id}.",
                )
            )
            continue

        before = {
            "objective_ids": list(skill.get("objective_ids", [])),
            "asset_ids": list(skill.get("asset_ids", [])),
            "misconception_ids": list(skill.get("misconception_ids", [])),
        }
        updated = False
        evidence_codes = set(issue.get("evidence") or [])
        expected_objectives = sorted(objective_ids_by_skill.get(skill_id, []))
        expected_assets = sorted(asset_ids_by_skill.get(skill_id, []))
        expected_misconceptions = sorted(misconception_ids_by_skill.get(skill_id, []))

        if "missing_objective_ref" in evidence_codes and expected_objectives and sorted(skill.get("objective_ids", [])) != expected_objectives:
            skill["objective_ids"] = expected_objectives
            updated = True
        if "missing_asset_ref" in evidence_codes and expected_assets and sorted(skill.get("asset_ids", [])) != expected_assets:
            skill["asset_ids"] = expected_assets
            updated = True
        if "missing_misconception_ref" in evidence_codes and expected_misconceptions and sorted(skill.get("misconception_ids", [])) != expected_misconceptions:
            skill["misconception_ids"] = expected_misconceptions
            updated = True

        after = {
            "objective_ids": list(skill.get("objective_ids", [])),
            "asset_ids": list(skill.get("asset_ids", [])),
            "misconception_ids": list(skill.get("misconception_ids", [])),
        }
        logs.append(
            _log_entry(
                action="sync_skill_refs",
                status="applied" if updated else "skipped",
                issue_id=issue["issue_id"],
                rule_name="sync_skill_refs_from_current_links",
                reason=(
                    f"Synchronized only fields implicated by {sorted(evidence_codes)}."
                    if updated
                    else "No change needed after recomputing current skill links."
                ),
                target_object_ids=[skill_id],
                changed_object_ids=[skill_id] if updated else [],
                before=before,
                after=after,
                summary=(
                    f"Synchronized derived references for skill {skill_id}."
                    if updated
                    else f"Skill {skill_id} references already matched current links."
                ),
            )
        )
    return logs


def _repair_low_confidence_marks(graph_payload: dict, issues: list[dict]) -> list[dict[str, object]]:
    logs: list[dict[str, object]] = []
    existing_pairs = {(mark["object_id"], mark["confidence"]) for mark in graph_payload["confidence_marks"]}
    for issue in issues:
        if issue["issue_type"] != "low_confidence" or not issue["auto_repairable"]:
            continue
        object_id = issue["target_object_ids"][0]
        if (object_id, "low") in existing_pairs:
            logs.append(
                _log_entry(
                    action="add_low_confidence_mark",
                    status="skipped",
                    issue_id=issue["issue_id"],
                    rule_name="add_low_confidence_mark_for_unsupported_high_confidence",
                    reason=f"Low-confidence mark already exists for {object_id}.",
                    target_object_ids=[object_id],
                    changed_object_ids=[],
                    before={"confidence_marks": "existing low-confidence mark present"},
                    after={"confidence_marks": "unchanged"},
                    summary=f"Skipped low-confidence mark for {object_id}; mark already present.",
                )
            )
            continue
        before_count = len(graph_payload["confidence_marks"])
        graph_payload["confidence_marks"].append(
            GraphConfidence.model_validate(
                {
                    "object_type": _object_type_for_id(object_id),
                    "object_id": object_id,
                    "confidence": "low",
                    "reason_codes": ["weak_source_support"],
                    "notes": issue["description"],
                }
            ).model_dump()
        )
        existing_pairs.add((object_id, "low"))
        logs.append(
            _log_entry(
                action="add_low_confidence_mark",
                status="applied",
                issue_id=issue["issue_id"],
                rule_name="add_low_confidence_mark_for_unsupported_high_confidence",
                reason=issue["description"],
                target_object_ids=[object_id],
                changed_object_ids=[object_id],
                before={"confidence_mark_count": before_count},
                after={"confidence_mark_count": len(graph_payload["confidence_marks"]), "added_confidence": "low"},
                summary=f"Added low-confidence mark for {object_id}.",
            )
        )
    return logs


def _repair_objective_asset_gaps(
    graph_payload: dict, assets_payload: dict, issues: list[dict]
) -> list[dict[str, object]]:
    logs: list[dict[str, object]] = []
    existing_asset_ids = {asset["asset_id"] for asset in assets_payload["assets"]}
    objective_by_id = {objective["objective_id"]: objective for objective in graph_payload["learning_objectives"]}

    for issue in issues:
        if issue["issue_type"] != "asset_gap" or "objective_missing_asset" not in (issue.get("evidence") or []):
            continue
        objective_id = issue["target_object_ids"][0]
        objective = objective_by_id.get(objective_id)
        if objective is None:
            logs.append(
                _log_entry(
                    action="create_objective_stub_asset",
                    status="skipped",
                    issue_id=issue["issue_id"],
                    rule_name="create_objective_explanation_stub",
                    reason=f"Objective {objective_id} was not found.",
                    target_object_ids=[objective_id],
                    changed_object_ids=[],
                    before=None,
                    after=None,
                    summary=f"Skipped objective stub creation for missing objective {objective_id}.",
                )
            )
            continue
        before_count = len(assets_payload["assets"])
        asset_id = make_stable_id("asset", f"stub_{objective_id}", existing_asset_ids)
        existing_asset_ids.add(asset_id)
        assets_payload["assets"].append(
            LearningAsset.model_validate(
                {
                    "asset_id": asset_id,
                    "asset_type": "explanation",
                    "title": f"Stub explanation for {objective_id}",
                    "skill_ids": [objective["skill_id"]],
                    "objective_ids": [objective_id],
                    "body": f"Stub explanation asset created to cover objective {objective_id}.",
                    "source_origin": "repaired",
                    "status": "draft",
                    "confidence": "low",
                }
            ).model_dump()
        )
        logs.append(
            _log_entry(
                action="create_objective_stub_asset",
                status="applied",
                issue_id=issue["issue_id"],
                rule_name="create_objective_explanation_stub",
                reason=issue["description"],
                target_object_ids=[objective_id],
                changed_object_ids=[asset_id],
                before={"asset_count": before_count, "grounded_asset_present": False},
                after={"asset_count": len(assets_payload["assets"]), "created_asset_id": asset_id},
                summary=f"Created explanation stub asset {asset_id} for objective {objective_id}.",
            )
        )
    return logs


def _repair_misconception_gaps(
    graph_payload: dict, assets_payload: dict, issues: list[dict]
) -> list[dict[str, object]]:
    logs: list[dict[str, object]] = []
    existing_asset_ids = {asset["asset_id"] for asset in assets_payload["assets"]}
    misconception_by_id = {item["misconception_id"]: item for item in graph_payload["misconceptions"]}
    objective_ids_by_skill: dict[str, list[str]] = {}
    for objective in graph_payload["learning_objectives"]:
        objective_ids_by_skill.setdefault(objective["skill_id"], []).append(objective["objective_id"])

    for issue in issues:
        if issue["issue_type"] != "asset_gap" or "high_severity_misconception_missing_remediation" not in (
            issue.get("evidence") or []
        ):
            continue
        misconception_id = issue["target_object_ids"][0]
        misconception = misconception_by_id.get(misconception_id)
        if misconception is None:
            continue
        objective_ids = sorted(objective_ids_by_skill.get(misconception["skill_id"], []))
        if not objective_ids:
            logs.append(
                _log_entry(
                    action="create_misconception_stub_asset",
                    status="skipped",
                    issue_id=issue["issue_id"],
                    rule_name="create_misconception_remediation_stub",
                    reason="No objective coverage exists for the misconception's skill.",
                    target_object_ids=[misconception_id],
                    changed_object_ids=[],
                    before={"objective_ids_for_skill": []},
                    after={"asset_created": False},
                    summary=f"Skipped remediation stub for {misconception_id}: no objective coverage for its skill.",
                )
            )
            continue
        before_count = len(assets_payload["assets"])
        asset_id = make_stable_id("asset", f"stub_{misconception_id}", existing_asset_ids)
        existing_asset_ids.add(asset_id)
        assets_payload["assets"].append(
            LearningAsset.model_validate(
                {
                    "asset_id": asset_id,
                    "asset_type": "remediation_snippet",
                    "title": f"Stub remediation for {misconception_id}",
                    "skill_ids": [misconception["skill_id"]],
                    "objective_ids": objective_ids,
                    "misconception_ids": [misconception_id],
                    "body": f"Stub remediation asset created for misconception {misconception_id}.",
                    "source_origin": "repaired",
                    "status": "draft",
                    "confidence": "low",
                }
            ).model_dump()
        )
        logs.append(
            _log_entry(
                action="create_misconception_stub_asset",
                status="applied",
                issue_id=issue["issue_id"],
                rule_name="create_misconception_remediation_stub",
                reason=issue["description"],
                target_object_ids=[misconception_id],
                changed_object_ids=[asset_id],
                before={"asset_count": before_count, "grounded_remediation_present": False},
                after={"asset_count": len(assets_payload["assets"]), "created_asset_id": asset_id},
                summary=f"Created remediation stub asset {asset_id} for misconception {misconception_id}.",
            )
        )
    return logs


def _update_issue_statuses(critique_payload: dict, graph: GraphArtifact, assets: AssetsArtifact) -> CritiqueArtifact:
    objective_asset_ids = {
        objective_id for asset in assets.assets for objective_id in asset.objective_ids
    }
    grounded_objective_asset_ids = {
        objective_id
        for asset in assets.assets
        if asset.source_origin != "repaired"
        for objective_id in asset.objective_ids
    }
    misconception_asset_ids = {
        misconception_id for asset in assets.assets for misconception_id in asset.misconception_ids or []
    }
    grounded_misconception_asset_ids = {
        misconception_id
        for asset in assets.assets
        if asset.source_origin != "repaired"
        for misconception_id in asset.misconception_ids or []
    }
    confidence_ids = {mark.object_id for mark in graph.confidence_marks if mark.confidence == "low"}
    skill_by_id = {skill.skill_id: skill for skill in graph.skill_nodes}

    for issue in critique_payload["issues"]:
        issue["status"] = _resolved_status(
            issue,
            objective_asset_ids,
            grounded_objective_asset_ids,
            misconception_asset_ids,
            grounded_misconception_asset_ids,
            confidence_ids,
            skill_by_id,
        )

    return CritiqueArtifact.model_validate_and_schema(critique_payload)


def _resolved_status(
    issue: dict,
    objective_asset_ids: set[str],
    grounded_objective_asset_ids: set[str],
    misconception_asset_ids: set[str],
    grounded_misconception_asset_ids: set[str],
    confidence_ids: set[str],
    skill_by_id: dict[str, SkillNode],
) -> str:
    issue_type = issue["issue_type"]
    target_id = issue["target_object_ids"][0]
    evidence = set(issue.get("evidence") or [])

    if issue_type == "graph_integrity" and issue["auto_repairable"]:
        skill = skill_by_id.get(target_id)
        if skill is None:
            return "needs_oracle"
        evidence = set(issue.get("evidence") or [])
        if "missing_objective_ref" in evidence and not skill.objective_ids:
            return "needs_oracle"
        if "missing_asset_ref" in evidence and not skill.asset_ids:
            return "needs_oracle"
        if "missing_misconception_ref" in evidence and not skill.misconception_ids:
            return "needs_oracle"
        return "repaired"
    if issue_type == "asset_gap" and "objective_missing_asset" in evidence:
        if target_id not in objective_asset_ids:
            return "needs_oracle"
        return "repaired" if target_id in grounded_objective_asset_ids else "needs_oracle"
    if issue_type == "asset_gap" and "high_severity_misconception_missing_remediation" in evidence:
        if target_id not in misconception_asset_ids:
            return "needs_oracle"
        return "repaired" if target_id in grounded_misconception_asset_ids else "needs_oracle"
    if issue_type == "low_confidence" and issue["auto_repairable"]:
        return "repaired" if target_id in confidence_ids else "needs_oracle"
    if issue["auto_repairable"]:
        return "needs_oracle"
    return "needs_oracle"


def _object_type_for_id(object_id: str) -> str:
    if object_id.startswith("sql_"):
        return "SkillNode"
    if object_id.startswith("edge_"):
        return "PrerequisiteEdge"
    if object_id.startswith("obj_"):
        return "LearningObjective"
    if object_id.startswith("mc_"):
        return "Misconception"
    if object_id.startswith("ev_"):
        return "MasteryEvidence"
    if object_id.startswith("asset_"):
        return "LearningAsset"
    raise ValueError(f"Unsupported object id for confidence mark: {object_id}")


def _log_entry(
    *,
    action: str,
    status: str,
    issue_id: str | None,
    rule_name: str,
    reason: str,
    target_object_ids: list[str],
    changed_object_ids: list[str],
    before: dict | None,
    after: dict | None,
    summary: str,
) -> dict[str, object]:
    return {
        "action": action,
        "status": status,
        "issue_id": issue_id,
        "rule_name": rule_name,
        "reason": reason,
        "target_object_ids": target_object_ids,
        "changed_object_ids": changed_object_ids,
        "before": before,
        "after": after,
        "summary": summary,
    }
