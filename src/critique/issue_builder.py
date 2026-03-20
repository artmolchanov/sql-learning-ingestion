from __future__ import annotations

from dataclasses import dataclass, field

from src.models.critique import CritiqueArtifact, CritiqueIssue


@dataclass(frozen=True, slots=True)
class DeterministicFinding:
    issue_type: str
    severity: str
    description: str
    target_object_ids: tuple[str, ...]
    proposed_action: str
    auto_repairable: bool
    evidence: tuple[str, ...] = field(default_factory=tuple)


def build_critique_artifact(run_id: str, findings: list[DeterministicFinding]) -> CritiqueArtifact:
    ordered_findings = sorted(
        findings,
        key=lambda item: (
            item.issue_type,
            item.severity,
            item.target_object_ids,
            item.description,
            item.proposed_action,
        ),
    )
    return CritiqueArtifact.model_validate_and_schema(
        {
            "run_id": run_id,
            "issues": [
                CritiqueIssue.model_validate(
                    {
                        "issue_id": f"crit_{index:03d}",
                        "issue_type": finding.issue_type,
                        "severity": finding.severity,
                        "description": finding.description,
                        "target_object_ids": list(finding.target_object_ids),
                        "proposed_action": finding.proposed_action,
                        "auto_repairable": finding.auto_repairable,
                        "evidence": list(finding.evidence) or None,
                        "status": "open",
                    }
                ).model_dump()
                for index, finding in enumerate(ordered_findings, start=1)
            ],
        }
    )
