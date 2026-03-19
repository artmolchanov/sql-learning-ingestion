from __future__ import annotations

from typing import Any

from pydantic import Field, StringConstraints
from typing_extensions import Annotated

from src.models.common import StrictModel, dump_model_for_schema, validate_with_json_schema
from src.models.enums import (
    CognitiveLevel,
    Confidence,
    DepthLevel,
    EvidenceType,
    GraphObjectType,
    PriorityLevel,
    ReasonCode,
    RelationType,
    ReviewStatus,
    SkillCategory,
)

DomainId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]+$")]
SkillId = Annotated[str, StringConstraints(pattern=r"^sql_[a-z0-9_]+$")]
EdgeId = Annotated[str, StringConstraints(pattern=r"^edge_[a-z0-9_]+$")]
ObjectiveId = Annotated[str, StringConstraints(pattern=r"^obj_[a-z0-9_]+$")]
MisconceptionId = Annotated[str, StringConstraints(pattern=r"^mc_[a-z0-9_]+$")]
EvidenceId = Annotated[str, StringConstraints(pattern=r"^ev_[a-z0-9_]+$")]
AssetId = Annotated[str, StringConstraints(pattern=r"^asset_[a-z0-9_]+$")]
ProfileId = Annotated[str, StringConstraints(pattern=r"^lp_[a-z0-9_]+$")]


class LearnerGoalProfile(StrictModel):
    profile_id: ProfileId
    name: Annotated[str, StringConstraints(pattern=r"^(beginner|partial_familiarity|refresher)$")]
    goal_statement: str
    assumed_known_skills: list[str]
    target_skills: list[str] = Field(min_length=1)
    priority_misconceptions: list[str]
    skip_rules: list[str] | None = None
    preferred_asset_mix: list[str] | None = None
    notes: str | None = None


class SkillNode(StrictModel):
    skill_id: SkillId
    name: str
    description: str
    category: SkillCategory
    depth_level: DepthLevel
    status: ReviewStatus
    confidence: Confidence
    aliases: list[str] | None = None
    source_refs: list[str] | None = None
    objective_ids: list[ObjectiveId] | None = None
    asset_ids: list[AssetId] | None = None
    misconception_ids: list[MisconceptionId] | None = None
    notes: str | None = None


class PrerequisiteEdge(StrictModel):
    edge_id: EdgeId
    from_skill_id: SkillId
    to_skill_id: SkillId
    relation_type: RelationType
    rationale: str
    confidence: Confidence
    source_refs: list[str] | None = None
    review_status: str | None = None


class LearningObjective(StrictModel):
    objective_id: ObjectiveId
    skill_id: SkillId
    statement: str
    cognitive_level: CognitiveLevel
    evidence_ids: list[EvidenceId] = Field(min_length=1)
    examples: list[str] | None = None
    constraints: list[str] | None = None
    priority: PriorityLevel | None = None


class Misconception(StrictModel):
    misconception_id: MisconceptionId
    skill_id: SkillId
    label: str
    description: str
    severity: PriorityLevel
    repair_strategy: str
    trigger_patterns: list[str] | None = None
    example_wrong_answer: str | None = None
    example_fix: str | None = None
    confidence: Confidence | None = None


class MasteryEvidence(StrictModel):
    evidence_id: EvidenceId
    skill_id: SkillId
    evidence_type: EvidenceType
    rubric: str
    pass_criteria: str
    objective_ids: list[ObjectiveId] | None = None
    checker_type: str | None = None
    example_prompts: list[str] | None = None
    notes: str | None = None


class GraphConfidence(StrictModel):
    object_type: GraphObjectType
    object_id: str
    confidence: Confidence
    reason_codes: list[ReasonCode] = Field(min_length=1)
    notes: str | None = None


class GraphArtifact(StrictModel):
    domain_id: DomainId
    version: str
    final_goal: str
    skill_nodes: list[SkillNode]
    prerequisite_edges: list[PrerequisiteEdge]
    learning_objectives: list[LearningObjective]
    misconceptions: list[Misconception]
    mastery_evidence: list[MasteryEvidence]
    confidence_marks: list[GraphConfidence]

    def validate_schema(self) -> None:
        validate_with_json_schema(dump_model_for_schema(self), "graph.schema.json")

    @classmethod
    def model_validate_and_schema(cls, data: Any) -> "GraphArtifact":
        model = cls.model_validate(data)
        model.validate_schema()
        return model
