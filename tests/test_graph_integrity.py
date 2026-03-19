from __future__ import annotations

from src.graph.integrity import (
    check_coverage,
    check_referential_integrity,
    detect_prerequisite_cycles,
    find_duplicate_ids,
    validate_graph_artifacts,
)
from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload


def build_valid_artifacts() -> tuple[GraphArtifact, AssetsArtifact]:
    return (
        GraphArtifact.model_validate_and_schema(make_valid_graph_payload()),
        AssetsArtifact.model_validate_and_schema(make_valid_assets_payload()),
    )


def test_validate_graph_artifacts_returns_no_issues_for_valid_fixture() -> None:
    graph, assets = build_valid_artifacts()
    issues = validate_graph_artifacts(graph, assets, core_skill_ids={"sql_select_from"})
    assert issues == []


def test_duplicate_id_detection_flags_asset_and_skill_collisions() -> None:
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"][1]["asset_id"] = "asset_expl_select_from_01"

    graph = GraphArtifact.model_validate_and_schema(graph_payload)
    assets = AssetsArtifact.model_validate(assets_payload)

    issues = find_duplicate_ids(graph, assets)
    assert [issue.code for issue in issues] == ["duplicate_id"]
    assert issues[0].object_id == "asset_expl_select_from_01"


def test_referential_integrity_flags_missing_objective_and_confidence_target() -> None:
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"][0]["objective_ids"] = ["obj_missing"]
    graph_payload["confidence_marks"][0]["object_id"] = "sql_missing"

    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate(assets_payload)

    issues = check_referential_integrity(graph, assets)
    codes = sorted(issue.code for issue in issues)
    assert codes == ["missing_confidence_target", "missing_objective_ref"]


def test_cycle_detection_finds_prerequisite_loop() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"].append(
        {
            "skill_id": "sql_where",
            "name": "WHERE",
            "description": "Filter rows.",
            "category": "procedure",
            "depth_level": "intro",
            "status": "draft",
            "confidence": "high",
        }
    )
    graph_payload["prerequisite_edges"] = [
        {
            "edge_id": "edge_select_to_where",
            "from_skill_id": "sql_select_from",
            "to_skill_id": "sql_where",
            "relation_type": "hard_prereq",
            "rationale": "Need query shape first.",
            "confidence": "high",
        },
        {
            "edge_id": "edge_where_to_select",
            "from_skill_id": "sql_where",
            "to_skill_id": "sql_select_from",
            "relation_type": "hard_prereq",
            "rationale": "Bad inverse edge.",
            "confidence": "high",
        },
    ]

    graph = GraphArtifact.model_validate_and_schema(graph_payload)

    issues = detect_prerequisite_cycles(graph)
    assert len(issues) == 1
    assert issues[0].code == "prerequisite_cycle"
    assert "sql_select_from -> sql_where -> sql_select_from" in issues[0].message


def test_coverage_checks_flag_missing_objective_asset_and_remediation() -> None:
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = []

    graph = GraphArtifact.model_validate_and_schema(graph_payload)
    assets = AssetsArtifact.model_validate_and_schema(assets_payload)

    issues = check_coverage(graph, assets, core_skill_ids={"sql_select_from"})
    codes = sorted(issue.code for issue in issues)
    assert codes == [
        "core_skill_missing_teaching_asset",
        "high_severity_misconception_missing_remediation",
        "objective_missing_asset",
    ]


def test_coverage_accepts_any_linked_asset_for_objective_and_core_skill_presence() -> None:
    graph = GraphArtifact.model_validate_and_schema(make_valid_graph_payload())
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = [
        {
            "asset_id": "asset_mini_select_from_01",
            "asset_type": "mini_assessment",
            "title": "SELECT FROM check",
            "skill_ids": ["sql_select_from"],
            "objective_ids": ["obj_select_from_01"],
            "body": "Write a simple query.",
            "source_origin": "authored",
            "status": "draft",
        },
        {
            "asset_id": "asset_hint_select_from_01",
            "asset_type": "hint_ladder",
            "title": "SELECT star fix",
            "skill_ids": ["sql_select_from"],
            "objective_ids": ["obj_select_from_01"],
            "misconception_ids": ["mc_select_star_means_all_rows"],
            "body": "Hint sequence for correcting the misconception.",
            "source_origin": "generated",
            "status": "draft",
        },
    ]
    assets = AssetsArtifact.model_validate_and_schema(assets_payload)

    issues = check_coverage(graph, assets, core_skill_ids={"sql_select_from"})
    assert issues == []


def test_referential_integrity_flags_skill_lists_that_point_to_missing_assets() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"][0]["asset_ids"] = ["asset_missing"]

    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate_and_schema(make_valid_assets_payload())

    issues = check_referential_integrity(graph, assets)
    assert len(issues) == 1
    assert issues[0].code == "missing_asset_ref"
    assert issues[0].object_id == "sql_select_from"
