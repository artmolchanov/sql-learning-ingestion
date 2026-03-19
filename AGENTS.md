# AGENTS

This repository uses the word **agent** only as a conceptual role label.

For v0, almost everything should be implemented as **plain Python modules and functions**, not autonomous agent frameworks.

## Repository rules for AI coding agents and human contributors

1. Stay inside the upstream ingestion / learning-representation subsystem.
2. Do not build the downstream adaptive runtime.
3. Prefer deterministic validation whenever structure or invariants are involved.
4. Treat model outputs as untrusted until parsed and validated.
5. Keep all artifacts file-based and inspectable.
6. Do not introduce heavy orchestration frameworks.
7. Keep prompts provider-agnostic and isolated from core logic.
8. Do not add out-of-scope SQL concepts.
9. Every patch to graph artifacts must be traceable.
10. Add tests as soon as a module becomes non-trivial.

## Conceptual roles and owning modules

### Extractor
**Purpose**
Extract candidate pedagogical objects from normalized chunks.

**Owns**
- `src.extract.*`

**May use model**
Yes.

**Must not do**
- assign final truth status
- skip schema validation
- invent advanced SQL with high confidence

### Graph Builder
**Purpose**
Normalize candidates into a coherent graph and asset pack.

**Owns**
- `src.graph.*`

**May use model**
No. Accept normalized candidates only.

**Must do**
- stable IDs
- dedupe
- reference linking
- integrity validation hooks

### Critic
**Purpose**
Find coherence, coverage, and uncertainty problems.

**Owns**
- `src.critique.deterministic`
- `src.critique.llm_critic`
- `src.critique.issue_builder`

**May use model**
Yes, but only after deterministic findings are computed.

### Gap Resolver
**Purpose**
Apply safe auto-repairs.

**Owns**
- `src.critique.repair`

**May use model**
No for patch application. Optional suggestions only.

**Must not do**
- alter scope
- add major new unsupported prerequisites
- resolve contradictory sources without oracle input

### Question Generator
**Purpose**
Turn unresolved issues into a minimal clarification pack.

**Owns**
- `src.clarify.questions`

**May use model**
Yes for wording, but selection/ranking should also consider deterministic severity and impact.

### Graph Updater
**Purpose**
Apply oracle answers and update confidence / issue status.

**Owns**
- `src.update.*`

**May use model**
No for final patch application.

### Exporter
**Purpose**
Write final bundle and validate completeness.

**Owns**
- `src.export.*`

**May use model**
No.

### Evaluator
**Purpose**
Compare run outputs against gold/reference artifacts.

**Owns**
- `src.eval.*`

**May use model**
Not in baseline v0. Keep lexical / normalized matching first.

## Coding guidance

- Python 3.11+
- prefer Pydantic v2 models for typed objects
- use Typer for CLIs
- keep dependencies minimal
- no notebooks in the main execution path
- no hidden global state
- make functions small and testable
- use plain dict/json only at IO boundaries

## Artifact rules

Every run directory must be self-explanatory. Anyone should be able to inspect:

- what was loaded
- what the model proposed
- what was normalized
- what failed validation
- what was repaired
- what was escalated
- what changed after oracle answers
- how the final score compared to gold

## What not to do

- do not add LangChain/LangGraph just to simulate sophistication
- do not hide structural logic inside prompts
- do not let stub assets satisfy strong mastery coverage
- do not make ID generation nondeterministic
- do not use the gold pack in the ingestion path
- do not silently swallow validation failures
