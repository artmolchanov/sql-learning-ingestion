from enum import Enum


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SkillCategory(str, Enum):
    CONCEPT = "concept"
    PROCEDURE = "procedure"
    COMPOSITION = "composition"


class DepthLevel(str, Enum):
    INTRO = "intro"
    WORKING = "working"
    REINFORCEMENT = "reinforcement"


class ReviewStatus(str, Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    LOCKED = "locked"


class RelationType(str, Enum):
    HARD_PREREQ = "hard_prereq"
    SOFT_PREREQ = "soft_prereq"
    RECOMMENDED_BEFORE = "recommended_before"


class CognitiveLevel(str, Enum):
    IDENTIFY = "identify"
    EXPLAIN = "explain"
    APPLY = "apply"
    DEBUG = "debug"


class PriorityLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class EvidenceType(str, Enum):
    WRITE_QUERY = "write_query"
    INTERPRET_RESULT = "interpret_result"
    DEBUG_QUERY = "debug_query"
    CHOOSE_QUERY = "choose_query"


class AssetType(str, Enum):
    EXPLANATION = "explanation"
    WORKED_EXAMPLE = "worked_example"
    EXERCISE = "exercise"
    HINT_LADDER = "hint_ladder"
    REMEDIATION_SNIPPET = "remediation_snippet"
    CHECK_FOR_UNDERSTANDING = "check_for_understanding"
    MINI_ASSESSMENT = "mini_assessment"
    GLOSSARY_NOTE = "glossary_note"


class SourceOrigin(str, Enum):
    AUTHORED = "authored"
    EXTRACTED = "extracted"
    GENERATED = "generated"
    REPAIRED = "repaired"


class DifficultyLevel(str, Enum):
    INTRO = "intro"
    WORKING = "working"
    STRETCH = "stretch"


class IssueType(str, Enum):
    SCOPE_AMBIGUITY = "scope_ambiguity"
    MISSING_PREREQ = "missing_prereq"
    WRONG_PREREQ_DIRECTION = "wrong_prereq_direction"
    MISSING_OBJECTIVE = "missing_objective"
    MISSING_MISCONCEPTION = "missing_misconception"
    MISSING_EVIDENCE = "missing_evidence"
    ASSET_GAP = "asset_gap"
    LOW_CONFIDENCE = "low_confidence"
    GRAPH_INTEGRITY = "graph_integrity"
    DUPLICATE_ENTITY = "duplicate_entity"
    OUT_OF_SCOPE = "out_of_scope"
    UNSUPPORTED_CLAIM = "unsupported_claim"


class ProposedAction(str, Enum):
    AUTO_REPAIR = "auto_repair"
    ASK_ORACLE = "ask_oracle"
    MANUAL_REVIEW = "manual_review"
    NONE = "none"


class IssueStatus(str, Enum):
    OPEN = "open"
    REPAIRED = "repaired"
    NEEDS_ORACLE = "needs_oracle"
    CLOSED = "closed"
    REJECTED = "rejected"


class QuestionType(str, Enum):
    MISSING_CONCEPT = "missing_concept"
    MISSING_PREREQ = "missing_prereq"
    MISSING_EXAMPLE = "missing_example"
    DEPTH_CHOICE = "depth_choice"
    MISCONCEPTION_CHECK = "misconception_check"
    CONFLICT_RESOLUTION = "conflict_resolution"


class BlockingLevel(str, Enum):
    BLOCKING = "blocking"
    IMPORTANT = "important"
    NICE_TO_HAVE = "nice_to_have"


class GraphObjectType(str, Enum):
    SKILL_NODE = "SkillNode"
    PREREQUISITE_EDGE = "PrerequisiteEdge"
    LEARNING_OBJECTIVE = "LearningObjective"
    MISCONCEPTION = "Misconception"
    MASTERY_EVIDENCE = "MasteryEvidence"
    LEARNING_ASSET = "LearningAsset"


class ReasonCode(str, Enum):
    DIRECT_SOURCE_SUPPORT = "direct_source_support"
    INFERRED_FROM_STRUCTURE = "inferred_from_structure"
    WEAK_SOURCE_SUPPORT = "weak_source_support"
    CONFLICTING_SOURCES = "conflicting_sources"
    MISSING_EXAMPLE_SUPPORT = "missing_example_support"
    ORACLE_CONFIRMED = "oracle_confirmed"


class StageName(str, Enum):
    INGEST = "ingest"
    EXTRACTION = "extraction"
    GRAPH_BUILD = "graph_build"
    CRITIQUE = "critique"
    REPAIR = "repair"
    CLARIFICATION = "clarification"
    UPDATE = "update"
    EXPORT = "export"
    EVAL = "eval"


class RunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
