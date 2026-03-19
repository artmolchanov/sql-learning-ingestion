from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable


NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
MULTI_UNDERSCORE_RE = re.compile(r"_+")


def normalize_id_fragment(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    normalized = normalized.lower().strip()
    normalized = NON_ALNUM_RE.sub("_", normalized)
    normalized = MULTI_UNDERSCORE_RE.sub("_", normalized).strip("_")
    return normalized or "item"


def ensure_prefixed_id(prefix: str, value: str) -> str:
    fragment = normalize_id_fragment(value)
    expected_prefix = prefix if prefix.endswith("_") else f"{prefix}_"
    if fragment.startswith(expected_prefix):
        return fragment
    return f"{expected_prefix}{fragment}"


def make_stable_id(prefix: str, value: str, existing_ids: Iterable[str] | None = None) -> str:
    candidate = ensure_prefixed_id(prefix, value)
    if existing_ids is None:
        return candidate

    existing = set(existing_ids)
    if candidate not in existing:
        return candidate

    index = 2
    while True:
        suffixed = f"{candidate}_{index:02d}"
        if suffixed not in existing:
            return suffixed
        index += 1
