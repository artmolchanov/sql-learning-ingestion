from __future__ import annotations

from collections.abc import Mapping
from collections import defaultdict
from hashlib import sha1
from typing import Any

from src.graph.ids import make_stable_id, normalize_id_fragment
from src.models.assets import AssetsArtifact, LearningAsset
from src.models.common import StrictModel
from src.models.graph import (
    GraphArtifact,
    LearningObjective,
    MasteryEvidence,
    Misconception,
    PrerequisiteEdge,
    SkillNode,
)


class SeededSkillCandidate(StrictModel):
    name: str
    description: str
    category: str
    depth_level: str
    status: str = "draft"
    confidence: str = "medium"
    aliases: list[str] | None = None
    source_refs: list[str] | None = None


class SeededEdgeCandidate(StrictModel):
    from_skill: str
    to_skill: str
    relation_type: str
    rationale: str
    confidence: str = "medium"
    source_refs: list[str] | None = None


class SeededObjectiveCandidate(StrictModel):
    key: str
    skill_name: str
    statement: str
    cognitive_level: str
    evidence_keys: list[str]
    priority: str | None = None


class SeededMisconceptionCandidate(StrictModel):
    key: str
    skill_name: str
    label: str
    description: str
    severity: str
    repair_strategy: str
    confidence: str | None = None


class SeededEvidenceCandidate(StrictModel):
    key: str
    skill_name: str
    evidence_type: str
    rubric: str
    pass_criteria: str
    objective_keys: list[str] | None = None


class SeededAssetCandidate(StrictModel):
    key: str
    asset_type: str
    title: str
    skill_names: list[str]
    objective_keys: list[str]
    body: str
    source_origin: str
    status: str
    misconception_keys: list[str] | None = None
    confidence: str | None = None


class SeededCandidateBundle(StrictModel):
    domain_id: str
    version: str
    final_goal: str
    skills: list[SeededSkillCandidate]
    prerequisite_edges: list[SeededEdgeCandidate]
    learning_objectives: list[SeededObjectiveCandidate]
    misconceptions: list[SeededMisconceptionCandidate]
    mastery_evidence: list[SeededEvidenceCandidate]
    assets: list[SeededAssetCandidate]


def build_graph_artifacts(candidates: SeededCandidateBundle | dict[str, Any]) -> tuple[GraphArtifact, AssetsArtifact]:
    candidates = _coerce_seeded_candidate_bundle(candidates)
    deduped_skills = _dedupe_by_signature(
        candidates.skills,
        lambda item: (normalize_id_fragment(item.name), normalize_id_fragment(item.description)),
    )
    skill_records, skill_ids_by_name = _assign_skill_ids(deduped_skills)

    evidence_items, evidence_id_by_key = _build_evidence(candidates.mastery_evidence, skill_ids_by_name)
    objective_items, objective_id_by_key = _build_objectives(
        candidates.learning_objectives, skill_ids_by_name, evidence_id_by_key
    )
    misconception_items, misconception_id_by_key = _build_misconceptions(
        candidates.misconceptions, skill_ids_by_name
    )
    asset_items = _build_assets(candidates.assets, skill_ids_by_name, objective_id_by_key, misconception_id_by_key)
    edge_items = _build_edges(candidates.prerequisite_edges, skill_ids_by_name)
    skill_items = _build_skills(
        skill_records, objective_items, asset_items, misconception_items
    )

    graph = GraphArtifact.model_validate_and_schema(
        {
            "domain_id": candidates.domain_id,
            "version": candidates.version,
            "final_goal": candidates.final_goal,
            "skill_nodes": [item.model_dump() for item in skill_items],
            "prerequisite_edges": [item.model_dump() for item in edge_items],
            "learning_objectives": [item.model_dump() for item in objective_items],
            "misconceptions": [item.model_dump() for item in misconception_items],
            "mastery_evidence": [item.model_dump() for item in evidence_items],
            "confidence_marks": [],
        }
    )
    assets = AssetsArtifact.model_validate_and_schema(
        {
            "domain_id": candidates.domain_id,
            "version": candidates.version,
            "assets": [item.model_dump() for item in asset_items],
        }
    )
    return graph, assets


def _coerce_seeded_candidate_bundle(candidates: SeededCandidateBundle | dict[str, Any]) -> SeededCandidateBundle:
    if isinstance(candidates, SeededCandidateBundle):
        return candidates
    if not isinstance(candidates, Mapping):
        raise TypeError("candidates must be a SeededCandidateBundle or mapping")

    payload = dict(candidates)
    return SeededCandidateBundle.model_validate(
        {
            "domain_id": payload["domain_id"],
            "version": payload["version"],
            "final_goal": payload["final_goal"],
            "skills": [_filter_model_fields(SeededSkillCandidate, item) for item in payload["skills"]],
            "prerequisite_edges": [
                _filter_model_fields(SeededEdgeCandidate, item) for item in payload["prerequisite_edges"]
            ],
            "learning_objectives": [
                _filter_model_fields(SeededObjectiveCandidate, item) for item in payload["learning_objectives"]
            ],
            "misconceptions": [
                _filter_model_fields(SeededMisconceptionCandidate, item) for item in payload["misconceptions"]
            ],
            "mastery_evidence": [
                _filter_model_fields(SeededEvidenceCandidate, item) for item in payload["mastery_evidence"]
            ],
            "assets": [_filter_model_fields(SeededAssetCandidate, item) for item in payload["assets"]],
        }
    )


def _assign_skill_ids(
    skills: list[SeededSkillCandidate],
) -> tuple[list[tuple[SeededSkillCandidate, str]], dict[str, list[str]]]:
    existing_ids: set[str] = set()
    skill_records: list[tuple[SeededSkillCandidate, str]] = []
    skill_ids_by_name: dict[str, list[str]] = defaultdict(list)
    for skill in sorted(skills, key=lambda item: normalize_id_fragment(item.name)):
        skill_id = make_stable_id("sql", skill.name, existing_ids)
        existing_ids.add(skill_id)
        skill_records.append((skill, skill_id))
        skill_ids_by_name[skill.name].append(skill_id)
    return skill_records, dict(skill_ids_by_name)


def _build_skills(
    skill_records: list[tuple[SeededSkillCandidate, str]],
    objectives: list[LearningObjective],
    assets: list[LearningAsset],
    misconceptions: list[Misconception],
) -> list[SkillNode]:
    objective_ids_by_skill = _group_ids(objectives, "skill_id", "objective_id")
    asset_ids_by_skill = _group_ids_from_list(assets, "skill_ids", "asset_id")
    misconception_ids_by_skill = _group_ids(misconceptions, "skill_id", "misconception_id")

    return [
        SkillNode.model_validate(
            {
                "skill_id": skill_id,
                "name": skill.name,
                "description": skill.description,
                "category": skill.category,
                "depth_level": skill.depth_level,
                "status": skill.status,
                "confidence": skill.confidence,
                "aliases": skill.aliases,
                "source_refs": skill.source_refs,
                "objective_ids": objective_ids_by_skill.get(skill_id, None),
                "asset_ids": asset_ids_by_skill.get(skill_id, None),
                "misconception_ids": misconception_ids_by_skill.get(skill_id, None),
            }
        )
        for skill, skill_id in skill_records
    ]


def _build_edges(
    edges: list[SeededEdgeCandidate], skill_ids_by_name: dict[str, list[str]]
) -> list[PrerequisiteEdge]:
    deduped_edges = _dedupe_by_signature(
        edges,
        lambda item: (
            normalize_id_fragment(item.from_skill),
            normalize_id_fragment(item.to_skill),
            item.relation_type,
        ),
    )
    existing_ids: set[str] = set()
    built_edges: list[PrerequisiteEdge] = []
    for edge in sorted(
        deduped_edges,
        key=lambda item: (
            _primary_skill_id(skill_ids_by_name, item.from_skill),
            _primary_skill_id(skill_ids_by_name, item.to_skill),
            item.relation_type,
        ),
    ):
        edge_id = make_stable_id(
            "edge",
            f"{_primary_skill_id(skill_ids_by_name, edge.from_skill)}_to_{_primary_skill_id(skill_ids_by_name, edge.to_skill)}",
            existing_ids,
        )
        existing_ids.add(edge_id)
        built_edges.append(
            PrerequisiteEdge.model_validate(
                {
                    "edge_id": edge_id,
                    "from_skill_id": _primary_skill_id(skill_ids_by_name, edge.from_skill),
                    "to_skill_id": _primary_skill_id(skill_ids_by_name, edge.to_skill),
                    "relation_type": edge.relation_type,
                    "rationale": edge.rationale,
                    "confidence": edge.confidence,
                    "source_refs": edge.source_refs,
                }
            )
        )
    return built_edges


def _build_objectives(
    objectives: list[SeededObjectiveCandidate],
    skill_ids_by_name: dict[str, list[str]],
    evidence_id_by_key: dict[str, str],
) -> tuple[list[LearningObjective], dict[str, str]]:
    deduped_objectives = _dedupe_by_signature(
        objectives,
        lambda item: (normalize_id_fragment(item.skill_name), normalize_id_fragment(item.statement)),
    )
    existing_ids: set[str] = set()
    objective_id_by_key: dict[str, str] = {}
    built_objectives: list[LearningObjective] = []
    for objective in sorted(
        deduped_objectives,
        key=lambda item: (_primary_skill_id(skill_ids_by_name, item.skill_name), normalize_id_fragment(item.statement)),
    ):
        objective_id = make_stable_id(
            "obj",
            f"{_primary_skill_id(skill_ids_by_name, objective.skill_name)}_{objective.statement}",
            existing_ids,
        )
        existing_ids.add(objective_id)
        objective_id_by_key[objective.key] = objective_id
        built_objectives.append(
            LearningObjective.model_validate(
                {
                    "objective_id": objective_id,
                    "skill_id": _primary_skill_id(skill_ids_by_name, objective.skill_name),
                    "statement": objective.statement,
                    "cognitive_level": objective.cognitive_level,
                    "evidence_ids": [evidence_id_by_key[key] for key in objective.evidence_keys],
                    "priority": objective.priority,
                }
            )
        )
    return built_objectives, objective_id_by_key


def _build_misconceptions(
    misconceptions: list[SeededMisconceptionCandidate], skill_ids_by_name: dict[str, list[str]]
) -> tuple[list[Misconception], dict[str, str]]:
    deduped_misconceptions = _dedupe_by_signature(
        misconceptions,
        lambda item: (
            normalize_id_fragment(item.skill_name),
            normalize_id_fragment(item.label),
            normalize_id_fragment(item.description),
        ),
    )
    existing_ids: set[str] = set()
    misconception_id_by_key: dict[str, str] = {}
    built_misconceptions: list[Misconception] = []
    for misconception in sorted(
        deduped_misconceptions,
        key=lambda item: (_primary_skill_id(skill_ids_by_name, item.skill_name), normalize_id_fragment(item.label)),
    ):
        misconception_id = make_stable_id(
            "mc",
            f"{_primary_skill_id(skill_ids_by_name, misconception.skill_name)}_{misconception.label}",
            existing_ids,
        )
        existing_ids.add(misconception_id)
        misconception_id_by_key[misconception.key] = misconception_id
        built_misconceptions.append(
            Misconception.model_validate(
                {
                    "misconception_id": misconception_id,
                    "skill_id": _primary_skill_id(skill_ids_by_name, misconception.skill_name),
                    "label": misconception.label,
                    "description": misconception.description,
                    "severity": misconception.severity,
                    "repair_strategy": misconception.repair_strategy,
                    "confidence": misconception.confidence,
                }
            )
        )
    return built_misconceptions, misconception_id_by_key


def _build_evidence(
    evidence_items: list[SeededEvidenceCandidate], skill_ids_by_name: dict[str, list[str]]
) -> tuple[list[MasteryEvidence], dict[str, str]]:
    deduped_evidence = _dedupe_by_signature(
        evidence_items,
        lambda item: (
            normalize_id_fragment(item.skill_name),
            item.evidence_type,
            normalize_id_fragment(item.rubric),
            normalize_id_fragment(item.pass_criteria),
        ),
    )
    existing_ids: set[str] = set()
    evidence_id_by_key: dict[str, str] = {}
    built_evidence: list[MasteryEvidence] = []
    for evidence in sorted(
        deduped_evidence,
        key=lambda item: (
            _primary_skill_id(skill_ids_by_name, item.skill_name),
            item.evidence_type,
            normalize_id_fragment(item.rubric),
        ),
    ):
        evidence_id = make_stable_id(
            "ev",
            f"{_primary_skill_id(skill_ids_by_name, evidence.skill_name)}_{evidence.evidence_type}_{evidence.rubric}",
            existing_ids,
        )
        existing_ids.add(evidence_id)
        evidence_id_by_key[evidence.key] = evidence_id
        built_evidence.append(
            MasteryEvidence.model_validate(
                {
                    "evidence_id": evidence_id,
                    "skill_id": _primary_skill_id(skill_ids_by_name, evidence.skill_name),
                    "evidence_type": evidence.evidence_type,
                    "rubric": evidence.rubric,
                    "pass_criteria": evidence.pass_criteria,
                }
            )
        )
    return built_evidence, evidence_id_by_key


def _build_assets(
    assets: list[SeededAssetCandidate],
    skill_ids_by_name: dict[str, list[str]],
    objective_id_by_key: dict[str, str],
    misconception_id_by_key: dict[str, str],
) -> list[LearningAsset]:
    deduped_assets = _dedupe_by_signature(
        assets,
        lambda item: (
            item.asset_type,
            normalize_id_fragment(item.title),
            tuple(sorted(normalize_id_fragment(name) for name in item.skill_names)),
            tuple(sorted(item.objective_keys)),
            _body_discriminator(item.body),
        ),
    )
    existing_ids: set[str] = set()
    built_assets: list[LearningAsset] = []
    for asset in sorted(deduped_assets, key=lambda item: (item.asset_type, normalize_id_fragment(item.title))):
        asset_id = make_stable_id(
            "asset",
            f"{asset.asset_type}_{asset.title}",
            existing_ids,
        )
        existing_ids.add(asset_id)
        built_assets.append(
            LearningAsset.model_validate(
                {
                    "asset_id": asset_id,
                    "asset_type": asset.asset_type,
                    "title": asset.title,
                    "skill_ids": [_primary_skill_id(skill_ids_by_name, name) for name in asset.skill_names],
                    "objective_ids": [objective_id_by_key[key] for key in asset.objective_keys],
                    "body": asset.body,
                    "source_origin": asset.source_origin,
                    "status": asset.status,
                    "misconception_ids": [misconception_id_by_key[key] for key in asset.misconception_keys or []],
                    "confidence": asset.confidence,
                }
            )
        )
    return built_assets


def _dedupe_by_signature(items: list[StrictModel], signature_fn) -> list[StrictModel]:
    deduped: dict[tuple | str, StrictModel] = {}
    for item in items:
        signature = signature_fn(item)
        if signature not in deduped:
            deduped[signature] = item
    return list(deduped.values())


def _filter_model_fields(model_cls: type[StrictModel], payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise TypeError(f"Expected mapping payload for {model_cls.__name__}")
    return {key: value for key, value in payload.items() if key in model_cls.model_fields}


def _body_discriminator(body: str) -> str:
    return sha1(body.encode("utf-8")).hexdigest()[:12]


def _primary_skill_id(skill_ids_by_name: dict[str, list[str]], skill_name: str) -> str:
    try:
        return skill_ids_by_name[skill_name][0]
    except KeyError as exc:
        raise KeyError(f"Unknown skill referenced in seeded candidates: {skill_name}") from exc


def _group_ids(items: list[StrictModel], owner_attr: str, id_attr: str) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in items:
        grouped[getattr(item, owner_attr)].append(getattr(item, id_attr))
    return dict(grouped)


def _group_ids_from_list(items: list[StrictModel], owner_attr: str, id_attr: str) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in items:
        for owner_id in getattr(item, owner_attr):
            grouped[owner_id].append(getattr(item, id_attr))
    return dict(grouped)
