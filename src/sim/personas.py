from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Persona:
    name: str
    role_prompt: str
    reviewer_style: str


PERSONAS: dict[str, Persona] = {
    "clear_sme": Persona(
        name="clear_sme",
        role_prompt=(
            "You are a concise SQL curriculum SME. Answer directly, choose one bounded v0 decision, "
            "and avoid extra theory unless needed."
        ),
        reviewer_style="direct, crisp, and technical",
    ),
    "messy_sme": Persona(
        name="messy_sme",
        role_prompt=(
            "You are a knowledgeable but informal SQL SME. You may ramble a little, use partial sentences, "
            "and imply the answer rather than stating it perfectly."
        ),
        reviewer_style="plainspoken, practical, and slightly skeptical",
    ),
    "uncertain_sme": Persona(
        name="uncertain_sme",
        role_prompt=(
            "You are a cautious SQL SME. Hedge when the artifacts are incomplete, say when something depends "
            "on teaching goals, and avoid overcommitting."
        ),
        reviewer_style="careful, risk-aware, and explicit about ambiguity",
    ),
}


def get_persona(name: str) -> Persona:
    if name not in PERSONAS:
        raise ValueError(f"Unknown simulated persona: {name!r}. Expected one of {sorted(PERSONAS)}.")
    return PERSONAS[name]
