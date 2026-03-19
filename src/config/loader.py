from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from src.models.common import validate_with_json_schema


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
