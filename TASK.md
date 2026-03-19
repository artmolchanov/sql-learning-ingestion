# TASK

## Immediate build target

Implement a working v0 prototype for **bounded SQL learning-ingestion**.

The repository already defines the product scope and object model. Your job is to turn that into an executable, testable pipeline.

## Build constraints

- upstream ingestion / representation only
- one bounded SQL slice
- one clarification round maximum
- deterministic validation first
- GPT-5.4 assumed for model-based steps
- practical module/function design, not autonomous agents
- all outputs file-based and diffable

## Current priority order

1. make schemas and typed models real
2. make structural validation reliable
3. make ingestion and graph build deterministic on fixtures
4. add critique and safe repair
5. add clarification and update
6. export and evaluate against gold

## Definition of done for v0

A single command sequence should be able to:

1. load `data/raw/`
2. write normalized chunks
3. build a draft graph
4. produce critique issues
5. generate clarification questions
6. apply oracle answers
7. export final artifacts
8. produce an eval report vs `data/gold/`

## Hard scope guards

Do not implement:

- learner runtime behavior
- personalized lesson delivery
- online feedback loops
- joins, subqueries, windows, DDL, DML
- GUI authoring tools
- SQL execution engine
- distributed infrastructure

## Delivery expectation

Each phase must leave the repo in a state where:

- tests pass for the implemented modules
- artifacts are inspectable
- known invariants are enforced
- the next phase has minimal ambiguity

## Current milestone

Start with **Phase 1: models + validators**.

Concrete expectations:

- Pydantic models for all main artifacts
- JSON Schema loading / validation helpers
- deterministic ID normalization utilities
- prerequisite cycle detection
- reference integrity checks
- tests for valid and invalid fixtures

Only after that foundation is stable should extraction and critique be added.
