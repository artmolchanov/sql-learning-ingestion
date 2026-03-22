from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from src.models.common import REPO_ROOT, validate_with_json_schema


CONFIGS_DIR = REPO_ROOT / "configs"


def load_yaml_file(path: str | Path) -> Any:
    resolved_path = Path(path)
    if not resolved_path.exists():
        raise FileNotFoundError(f"YAML file not found: {resolved_path}")

    with resolved_path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)

    if payload is None:
        raise ValueError(f"YAML file is empty: {resolved_path}")

    return payload


def load_yaml_mapping(path: str | Path) -> dict[str, Any]:
    payload = load_yaml_file(path)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a mapping in YAML file: {Path(path)}")
    return payload


def load_domain_config(path: str | Path) -> dict[str, Any]:
    payload = load_yaml_mapping(path)
    validate_with_json_schema(payload, "domain-config.schema.json")
    return payload


def load_required_items_config(path: str | Path | None = None) -> dict[str, Any]:
    payload = load_yaml_mapping(path or (CONFIGS_DIR / "required_items.yaml"))
    required_keys = {
        "domain_id",
        "version",
        "required_objective_slots",
        "required_misconception_families",
        "required_mastery_evidence_slots",
    }
    missing_keys = sorted(required_keys - set(payload))
    if missing_keys:
        raise ValueError(f"Required items config missing keys: {', '.join(missing_keys)}")
    return payload


def load_eval_thresholds_config(path: str | Path | None = None) -> dict[str, Any]:
    payload = load_yaml_mapping(path or (CONFIGS_DIR / "eval_thresholds.yaml"))
    required_keys = {
        "structural_integrity_pass_rate_min",
        "critical_coverage_score_min",
        "unsupported_high_confidence_addition_rate_max",
        "export_completeness_score_min",
        "working_prototype_iws_min",
        "promising_iws_min",
    }
    missing_keys = sorted(required_keys - set(payload))
    if missing_keys:
        raise ValueError(f"Eval thresholds config missing keys: {', '.join(missing_keys)}")
    return payload
