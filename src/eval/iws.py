from __future__ import annotations


def compute_iws(
    *,
    gate_pass: int,
    thresholds: dict,
    primary_leaf_metrics: dict[str, dict],
) -> dict:
    weighted_leaves = {
        "OperationalLeverageScore": 0.20,
        "StructuralValidityScore": 0.25,
        "CriticalCoverageScore": 0.20,
        "CritiqueValueScore": 0.15,
        "ClarificationEfficiencyScore": 0.10,
        "RobustnessScore": 0.10,
    }
    included_weights = 0.0
    weighted_sum = 0.0
    included_leaf_metrics: list[str] = []
    missing_leaf_metrics: list[str] = []

    for metric_name, weight in weighted_leaves.items():
        metric = primary_leaf_metrics[metric_name]
        if metric["status"] == "unavailable" or metric["value"] is None:
            missing_leaf_metrics.append(metric_name)
            continue
        included_weights += weight
        weighted_sum += weight * metric["value"]
        included_leaf_metrics.append(metric_name)

    if included_weights == 0:
        iws_value = None
    else:
        iws_value = gate_pass * (weighted_sum / included_weights)

    classification = "not_working_yet"
    if gate_pass == 1 and iws_value is not None and iws_value >= thresholds["working_prototype_iws_min"]:
        classification = "working_prototype"
    elif gate_pass == 1 and iws_value is not None and iws_value >= thresholds["promising_iws_min"]:
        classification = "promising_but_not_ready"

    return {
        "iws_value": iws_value,
        "iws_mode": "renormalized",
        "iws_metric_coverage": included_weights,
        "included_leaf_metrics": included_leaf_metrics,
        "missing_leaf_metrics": missing_leaf_metrics,
        "classification": classification,
    }


def combine_weighted_metrics(metric_name: str, components: dict[str, tuple[float, dict]]) -> dict:
    included_weight = 0.0
    weighted_sum = 0.0
    statuses: set[str] = set()
    notes: list[str] = []

    for _, (weight, metric) in components.items():
        if metric["status"] == "unavailable" or metric["value"] is None:
            continue
        included_weight += weight
        weighted_sum += weight * metric["value"]
        statuses.add(metric["status"])
        if metric.get("notes"):
            notes.append(metric["notes"])

    if included_weight == 0:
        return {
            "value": None,
            "status": "unavailable",
            "notes": f"{metric_name} could not be computed because all component metrics were unavailable.",
        }

    status = "approximated" if "approximated" in statuses else "measured"
    return {
        "value": weighted_sum / included_weight,
        "status": status,
        "notes": "; ".join(sorted(set(notes))) or None,
    }
