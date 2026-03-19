from __future__ import annotations

from src.graph.build import SeededCandidateBundle, build_graph_artifacts
from src.graph.integrity import validate_graph_artifacts


def make_seeded_candidates() -> SeededCandidateBundle:
    return SeededCandidateBundle.model_validate(
        {
            "domain_id": "sql_single_table_v0",
            "version": "0.1.0",
            "final_goal": "Write basic SQL queries for simple analytical tasks on a single table",
            "skills": [
                {
                    "name": "Query Shape",
                    "description": "Understand SELECT ... FROM as the base query form.",
                    "category": "concept",
                    "depth_level": "intro",
                    "confidence": "high",
                },
                {
                    "name": "WHERE Filtering",
                    "description": "Filter rows with a simple WHERE condition.",
                    "category": "procedure",
                    "depth_level": "working",
                    "confidence": "high",
                },
                {
                    "name": "WHERE Filtering",
                    "description": "Filter rows with a simple WHERE condition.",
                    "category": "procedure",
                    "depth_level": "working",
                    "confidence": "high",
                },
            ],
            "prerequisite_edges": [
                {
                    "from_skill": "Query Shape",
                    "to_skill": "WHERE Filtering",
                    "relation_type": "hard_prereq",
                    "rationale": "Need the basic query form before filtering.",
                    "confidence": "high",
                }
            ],
            "learning_objectives": [
                {
                    "key": "obj_query_shape_apply",
                    "skill_name": "Query Shape",
                    "statement": "Write a simple SELECT FROM query.",
                    "cognitive_level": "apply",
                    "evidence_keys": ["ev_query_shape_write"],
                },
                {
                    "key": "obj_where_apply",
                    "skill_name": "WHERE Filtering",
                    "statement": "Write a query with a simple WHERE clause.",
                    "cognitive_level": "apply",
                    "evidence_keys": ["ev_where_write"],
                },
            ],
            "misconceptions": [
                {
                    "key": "mc_where_equals_text",
                    "skill_name": "WHERE Filtering",
                    "label": "Text predicate confusion",
                    "description": "Learner omits quotes around text values.",
                    "severity": "high",
                    "repair_strategy": "Show correct quoted string comparisons.",
                }
            ],
            "mastery_evidence": [
                {
                    "key": "ev_query_shape_write",
                    "skill_name": "Query Shape",
                    "evidence_type": "write_query",
                    "rubric": "Includes SELECT and FROM with the requested columns.",
                    "pass_criteria": "Names the correct table and columns.",
                },
                {
                    "key": "ev_where_write",
                    "skill_name": "WHERE Filtering",
                    "evidence_type": "write_query",
                    "rubric": "Uses WHERE with a valid simple predicate.",
                    "pass_criteria": "Predicate matches the request.",
                },
            ],
            "assets": [
                {
                    "key": "asset_query_shape_expl",
                    "asset_type": "explanation",
                    "title": "SELECT FROM basics",
                    "skill_names": ["Query Shape"],
                    "objective_keys": ["obj_query_shape_apply"],
                    "body": "A SELECT query picks columns from one table.",
                    "source_origin": "authored",
                    "status": "draft",
                },
                {
                    "key": "asset_where_expl",
                    "asset_type": "worked_example",
                    "title": "WHERE example",
                    "skill_names": ["WHERE Filtering"],
                    "objective_keys": ["obj_where_apply"],
                    "body": "Filter rows where department = 'Sales'.",
                    "source_origin": "authored",
                    "status": "draft",
                    "misconception_keys": ["mc_where_equals_text"],
                },
            ],
        }
    )


def test_build_graph_artifacts_produces_valid_graph_and_assets() -> None:
    graph, assets = build_graph_artifacts(make_seeded_candidates())

    assert graph.domain_id == "sql_single_table_v0"
    assert len(graph.skill_nodes) == 2
    assert len(assets.assets) == 2
    assert validate_graph_artifacts(graph, assets, core_skill_ids={"sql_query_shape", "sql_where_filtering"}) == []


def test_build_graph_artifacts_is_stable_across_repeated_runs() -> None:
    first_graph, first_assets = build_graph_artifacts(make_seeded_candidates())
    second_graph, second_assets = build_graph_artifacts(make_seeded_candidates())

    assert first_graph.model_dump() == second_graph.model_dump()
    assert first_assets.model_dump() == second_assets.model_dump()


def test_build_graph_assigns_stable_ids_and_dedupes_duplicates() -> None:
    graph, assets = build_graph_artifacts(make_seeded_candidates())

    assert [skill.skill_id for skill in graph.skill_nodes] == ["sql_query_shape", "sql_where_filtering"]
    assert [edge.edge_id for edge in graph.prerequisite_edges] == ["edge_sql_query_shape_to_sql_where_filtering"]
    assert len(graph.skill_nodes) == 2
    assert len(assets.assets) == 2


def test_build_graph_preserves_same_name_skills_with_different_descriptions() -> None:
    candidates = make_seeded_candidates().model_dump()
    candidates["skills"] = [
        {
            "name": "Query Shape",
            "description": "Understand the basic SQL query form.",
            "category": "concept",
            "depth_level": "intro",
            "confidence": "high",
        },
        {
            "name": "Query Shape",
            "description": "Recognize the clause order for a single-table query.",
            "category": "concept",
            "depth_level": "intro",
            "confidence": "high",
        },
    ]
    candidates["learning_objectives"] = [
        {
            "key": "obj_query_shape_a",
            "skill_name": "Query Shape",
            "statement": "Write a simple SELECT FROM query.",
            "cognitive_level": "apply",
            "evidence_keys": ["ev_query_shape_write"],
        }
    ]
    candidates["prerequisite_edges"] = []
    candidates["misconceptions"] = []
    candidates["mastery_evidence"] = [
        {
            "key": "ev_query_shape_write",
            "skill_name": "Query Shape",
            "evidence_type": "write_query",
            "rubric": "Includes SELECT and FROM with the requested columns.",
            "pass_criteria": "Names the correct table and columns.",
        }
    ]
    candidates["assets"] = [
        {
            "key": "asset_query_shape_expl",
            "asset_type": "explanation",
            "title": "SELECT FROM basics",
            "skill_names": ["Query Shape"],
            "objective_keys": ["obj_query_shape_a"],
            "body": "A SELECT query picks columns from one table.",
            "source_origin": "authored",
            "status": "draft",
        }
    ]
    graph, _ = build_graph_artifacts(candidates)

    assert len(graph.skill_nodes) == 2
    assert [skill.skill_id for skill in graph.skill_nodes] == ["sql_query_shape", "sql_query_shape_02"]


def test_build_graph_preserves_same_label_misconceptions_with_different_descriptions() -> None:
    candidates = make_seeded_candidates().model_dump()
    candidates["misconceptions"] = [
        {
            "key": "mc_where_text_1",
            "skill_name": "WHERE Filtering",
            "label": "Text predicate confusion",
            "description": "Learner omits quotes around text values.",
            "severity": "high",
            "repair_strategy": "Show correct quoted string comparisons.",
        },
        {
            "key": "mc_where_text_2",
            "skill_name": "WHERE Filtering",
            "label": "Text predicate confusion",
            "description": "Learner compares the wrong column when filtering text.",
            "severity": "high",
            "repair_strategy": "Contrast column choice with literal syntax.",
        },
    ]
    candidates["assets"] = [
        {
            "key": "asset_where_expl_1",
            "asset_type": "worked_example",
            "title": "WHERE example",
            "skill_names": ["WHERE Filtering"],
            "objective_keys": ["obj_where_apply"],
            "body": "Filter rows where department = 'Sales'.",
            "source_origin": "authored",
            "status": "draft",
            "misconception_keys": ["mc_where_text_1"],
        },
        {
            "key": "asset_where_expl_2",
            "asset_type": "worked_example",
            "title": "WHERE example 2",
            "skill_names": ["WHERE Filtering"],
            "objective_keys": ["obj_where_apply"],
            "body": "Filter rows where city = 'Berlin'.",
            "source_origin": "authored",
            "status": "draft",
            "misconception_keys": ["mc_where_text_2"],
        },
        {
            "key": "asset_query_shape_expl",
            "asset_type": "explanation",
            "title": "SELECT FROM basics",
            "skill_names": ["Query Shape"],
            "objective_keys": ["obj_query_shape_apply"],
            "body": "A SELECT query picks columns from one table.",
            "source_origin": "authored",
            "status": "draft",
        },
    ]
    graph, assets = build_graph_artifacts(candidates)

    assert len(graph.misconceptions) == 2
    assert len(assets.assets) == 3


def test_build_graph_preserves_same_title_assets_with_different_bodies() -> None:
    candidates = make_seeded_candidates().model_dump()
    candidates["assets"] = [
        {
            "key": "asset_where_expl_a",
            "asset_type": "worked_example",
            "title": "WHERE example",
            "skill_names": ["WHERE Filtering"],
            "objective_keys": ["obj_where_apply"],
            "body": "Filter rows where department = 'Sales'.",
            "source_origin": "authored",
            "status": "draft",
        },
        {
            "key": "asset_where_expl_b",
            "asset_type": "worked_example",
            "title": "WHERE example",
            "skill_names": ["WHERE Filtering"],
            "objective_keys": ["obj_where_apply"],
            "body": "Filter rows where department = 'Engineering'.",
            "source_origin": "authored",
            "status": "draft",
        },
        {
            "key": "asset_query_shape_expl",
            "asset_type": "explanation",
            "title": "SELECT FROM basics",
            "skill_names": ["Query Shape"],
            "objective_keys": ["obj_query_shape_apply"],
            "body": "A SELECT query picks columns from one table.",
            "source_origin": "authored",
            "status": "draft",
        },
    ]
    _, assets = build_graph_artifacts(candidates)

    where_assets = [asset for asset in assets.assets if asset.title == "WHERE example"]
    assert len(where_assets) == 2
    assert [asset.asset_id for asset in where_assets] == [
        "asset_worked_example_where_example",
        "asset_worked_example_where_example_02",
    ]


def test_build_graph_accepts_extra_unused_fields_in_mapping_input() -> None:
    candidates = make_seeded_candidates().model_dump()
    candidates["unused_bundle_field"] = "ignored"
    candidates["skills"][0]["extra_unused_field"] = "ignored"
    candidates["assets"][0]["unused_asset_field"] = "ignored"

    graph, assets = build_graph_artifacts(candidates)

    assert graph.domain_id == "sql_single_table_v0"
    assert len(assets.assets) == 2
