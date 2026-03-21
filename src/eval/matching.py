from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from src.graph.ids import normalize_id_fragment
from src.models.assets import AssetsArtifact
from src.models.graph import GraphArtifact


NODE_TYPES = ("skill", "objective", "misconception", "evidence", "asset")


@dataclass(frozen=True, slots=True)
class MatchStats:
    predicted_count: int
    gold_count: int
    matched_count: int
    exact_match_count: int
    fallback_match_count: int
    matched_pred_ids: tuple[str, ...]
    matched_gold_ids: tuple[str, ...]


def match_nodes_by_type(pred_graph: GraphArtifact, pred_assets: AssetsArtifact, gold_graph: GraphArtifact, gold_assets: AssetsArtifact) -> dict[str, MatchStats]:
    predicted_nodes = _collect_nodes(pred_graph, pred_assets)
    gold_nodes = _collect_nodes(gold_graph, gold_assets)
    return {
        node_type: _match_node_group(predicted_nodes[node_type], gold_nodes[node_type])
        for node_type in NODE_TYPES
    }


def match_prerequisite_edges(pred_graph: GraphArtifact, gold_graph: GraphArtifact) -> MatchStats:
    pred_edges = {f"{edge.from_skill_id}|{edge.to_skill_id}|{edge.relation_type}": edge.edge_id for edge in pred_graph.prerequisite_edges}
    gold_edges = {f"{edge.from_skill_id}|{edge.to_skill_id}|{edge.relation_type}": edge.edge_id for edge in gold_graph.prerequisite_edges}
    matched_keys = sorted(set(pred_edges) & set(gold_edges))
    return MatchStats(
        predicted_count=len(pred_edges),
        gold_count=len(gold_edges),
        matched_count=len(matched_keys),
        exact_match_count=len(matched_keys),
        fallback_match_count=0,
        matched_pred_ids=tuple(sorted(pred_edges[key] for key in matched_keys)),
        matched_gold_ids=tuple(sorted(gold_edges[key] for key in matched_keys)),
    )


def prerequisite_direction_error_count(pred_graph: GraphArtifact, gold_graph: GraphArtifact) -> int:
    pred_pairs = {(edge.from_skill_id, edge.to_skill_id): edge for edge in pred_graph.prerequisite_edges}
    gold_pairs = {(edge.from_skill_id, edge.to_skill_id): edge for edge in gold_graph.prerequisite_edges}
    errors = 0
    for from_skill_id, to_skill_id in gold_pairs:
        if (to_skill_id, from_skill_id) in pred_pairs and (from_skill_id, to_skill_id) not in pred_pairs:
            errors += 1
    return errors


def is_sparse_gold(gold_graph: GraphArtifact, gold_assets: AssetsArtifact) -> bool:
    return (
        len(gold_graph.skill_nodes)
        + len(gold_graph.learning_objectives)
        + len(gold_graph.misconceptions)
        + len(gold_graph.mastery_evidence)
        + len(gold_assets.assets)
        + len(gold_graph.prerequisite_edges)
        == 0
    )


def _collect_nodes(graph: GraphArtifact, assets: AssetsArtifact) -> dict[str, dict[str, str]]:
    return {
        "skill": {skill.skill_id: skill.name for skill in graph.skill_nodes},
        "objective": {objective.objective_id: objective.statement for objective in graph.learning_objectives},
        "misconception": {misconception.misconception_id: misconception.label for misconception in graph.misconceptions},
        "evidence": {
            evidence.evidence_id: f"{evidence.evidence_type}:{evidence.rubric}:{evidence.pass_criteria}"
            for evidence in graph.mastery_evidence
        },
        "asset": {asset.asset_id: f"{asset.asset_type}:{asset.title}" for asset in assets.assets},
    }


def _match_node_group(predicted: dict[str, str], gold: dict[str, str]) -> MatchStats:
    exact_matches = sorted(set(predicted) & set(gold))
    unmatched_pred = {item_id: label for item_id, label in predicted.items() if item_id not in exact_matches}
    unmatched_gold = {item_id: label for item_id, label in gold.items() if item_id not in exact_matches}

    pred_by_label = _group_by_normalized_label(unmatched_pred)
    gold_by_label = _group_by_normalized_label(unmatched_gold)
    fallback_pred_ids: list[str] = []
    fallback_gold_ids: list[str] = []
    for label in sorted(set(pred_by_label) & set(gold_by_label)):
        pred_ids = pred_by_label[label]
        gold_ids = gold_by_label[label]
        match_count = min(len(pred_ids), len(gold_ids))
        fallback_pred_ids.extend(pred_ids[:match_count])
        fallback_gold_ids.extend(gold_ids[:match_count])

    return MatchStats(
        predicted_count=len(predicted),
        gold_count=len(gold),
        matched_count=len(exact_matches) + len(fallback_pred_ids),
        exact_match_count=len(exact_matches),
        fallback_match_count=len(fallback_pred_ids),
        matched_pred_ids=tuple(sorted(exact_matches + fallback_pred_ids)),
        matched_gold_ids=tuple(sorted(exact_matches + fallback_gold_ids)),
    )


def _group_by_normalized_label(values: dict[str, str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for item_id, label in values.items():
        grouped[normalize_id_fragment(label)].append(item_id)
    for item_ids in grouped.values():
        item_ids.sort()
    return grouped
