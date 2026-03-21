from __future__ import annotations

from src.critique.deterministic import critique_graph_artifacts
from tests.test_models import make_valid_assets_payload, make_valid_graph_payload
from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact


def test_deterministic_critique_generates_expected_issue_types() -> None:
    graph_payload = make_valid_graph_payload()
    assets_payload = make_valid_assets_payload()
    graph_payload["skill_nodes"].append(
        {
            "skill_id": "sql_join_basics",
            "name": "JOIN basics",
            "description": "Combine rows from two tables.",
            "category": "procedure",
            "depth_level": "intro",
            "status": "draft",
            "confidence": "high",
        }
    )
    graph_payload["prerequisite_edges"].append(
        {
            "edge_id": "edge_select_to_join",
            "from_skill_id": "sql_select_from",
            "to_skill_id": "sql_join_basics",
            "relation_type": "hard_prereq",
            "rationale": "Need select first.",
            "confidence": "high",
        }
    )

    graph = GraphArtifact.model_validate(graph_payload)
    assets = AssetsArtifact.model_validate(assets_payload)

    critique = critique_graph_artifacts(run_id="run_0001", graph=graph, assets=assets)
    issue_types = {issue.issue_type for issue in critique.issues}

    assert "out_of_scope" in issue_types
    assert "missing_objective" in issue_types
    assert "missing_evidence" in issue_types
    assert "missing_misconception" in issue_types
    assert "low_confidence" in issue_types


def test_deterministic_critique_maps_severity_and_actions() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["learning_objectives"] = []
    graph_payload["skill_nodes"][0]["objective_ids"] = []
    graph_payload["mastery_evidence"] = []
    assets_payload = make_valid_assets_payload()
    assets_payload["assets"] = []

    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=GraphArtifact.model_validate(graph_payload),
        assets=AssetsArtifact.model_validate(assets_payload),
        core_skill_ids={"sql_select_from"},
    )

    issues_by_type = {issue.issue_type: issue for issue in critique.issues}
    assert issues_by_type["missing_objective"].severity == "high"
    assert issues_by_type["missing_objective"].proposed_action == "ask_oracle"
    assert issues_by_type["missing_objective"].auto_repairable is False
    assert issues_by_type["asset_gap"].proposed_action == "auto_repair"
    assert issues_by_type["asset_gap"].auto_repairable is True


def test_deterministic_critique_surfaces_bounded_missing_prereqs() -> None:
    graph_payload = make_valid_graph_payload()
    graph_payload["skill_nodes"].extend(
        [
            {
                "skill_id": "sql_table_model",
                "name": "Table model",
                "description": "Understand rows columns and a single table.",
                "category": "concept",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "medium",
            },
            {
                "skill_id": "sql_order_by",
                "name": "ORDER BY",
                "description": "Sort rows by one column.",
                "category": "procedure",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "medium",
            },
            {
                "skill_id": "sql_limit",
                "name": "LIMIT",
                "description": "Keep the top few rows.",
                "category": "procedure",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "medium",
            },
            {
                "skill_id": "sql_aggregates",
                "name": "Aggregates",
                "description": "Use COUNT SUM and AVG.",
                "category": "procedure",
                "depth_level": "intro",
                "status": "draft",
                "confidence": "medium",
            },
            {
                "skill_id": "sql_group_by",
                "name": "GROUP BY",
                "description": "Group rows by one column.",
                "category": "composition",
                "depth_level": "working",
                "status": "draft",
                "confidence": "medium",
            },
        ]
    )
    assets_payload = make_valid_assets_payload()

    critique = critique_graph_artifacts(
        run_id="run_0001",
        graph=GraphArtifact.model_validate(graph_payload),
        assets=AssetsArtifact.model_validate(assets_payload),
    )

    prereq_issue_types = {issue.issue_type for issue in critique.issues}
    assert "missing_prereq" in prereq_issue_types
    prereq_targets = {tuple(issue.target_object_ids) for issue in critique.issues if issue.issue_type == "missing_prereq"}
    assert ("sql_aggregates", "sql_group_by") in prereq_targets
    assert ("sql_table_model", "sql_group_by") in prereq_targets
    assert ("sql_order_by", "sql_limit") in prereq_targets
