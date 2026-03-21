from __future__ import annotations

from typing import Any

from src.eval.matching import MatchStats


def precision_recall_f1(match: MatchStats) -> dict[str, float | None]:
    precision = _safe_ratio(match.matched_count, match.predicted_count)
    recall = _safe_ratio(match.matched_count, match.gold_count)
    if precision is None or recall is None or (precision + recall) == 0:
        f1 = None
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1}


def aggregate_node_metrics(node_matches: dict[str, MatchStats]) -> dict[str, Any]:
    by_type: dict[str, Any] = {}
    total_predicted = 0
    total_gold = 0
    total_matched = 0
    for node_type, match in node_matches.items():
        by_type[node_type] = {
            **precision_recall_f1(match),
            "predicted_count": match.predicted_count,
            "gold_count": match.gold_count,
            "matched_count": match.matched_count,
            "exact_match_count": match.exact_match_count,
            "fallback_match_count": match.fallback_match_count,
        }
        total_predicted += match.predicted_count
        total_gold += match.gold_count
        total_matched += match.matched_count

    overall = precision_recall_f1(
        MatchStats(
            predicted_count=total_predicted,
            gold_count=total_gold,
            matched_count=total_matched,
            exact_match_count=0,
            fallback_match_count=0,
            matched_pred_ids=(),
            matched_gold_ids=(),
        )
    )
    overall.update(
        {
            "predicted_count": total_predicted,
            "gold_count": total_gold,
            "matched_count": total_matched,
        }
    )
    return {"overall": overall, "by_type": by_type}


def edge_metrics(edge_match: MatchStats) -> dict[str, Any]:
    return {
        **precision_recall_f1(edge_match),
        "predicted_count": edge_match.predicted_count,
        "gold_count": edge_match.gold_count,
        "matched_count": edge_match.matched_count,
    }


def critical_recall(matched_gold_ids: set[str], gold_ids: set[str]) -> float | None:
    return _safe_ratio(len(matched_gold_ids & gold_ids), len(gold_ids))


def mastery_evidence_coverage(matched_gold_evidence_ids: set[str], gold_evidence_ids: set[str]) -> float | None:
    return _safe_ratio(len(matched_gold_evidence_ids & gold_evidence_ids), len(gold_evidence_ids))


def _safe_ratio(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator / denominator
