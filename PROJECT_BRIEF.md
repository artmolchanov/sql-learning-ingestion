# PROJECT_BRIEF

## Purpose

Build a small, inspectable prototype that converts raw SQL teaching materials into a structured learning representation for a bounded SQL slice.

The system is **upstream** of a future adaptive learning runtime. Its job is to produce the structured ingredients that later runtime logic could use for dynamic delivery.

## Problem statement

Experts usually author:

- notes
- lesson outlines
- slides
- example queries
- exercises
- tacit explanations

Adaptive learning systems need:

- explicit skills
- explicit prerequisites
- objectives
- misconception coverage
- mastery evidence
- aligned learning assets
- uncertainty markers
- traceable run artifacts

This prototype closes that gap.

## Bounded domain

Goal:

> Learner wants to write basic SQL queries for simple analytical tasks on a single table.

Supported profiles:

- beginner
- partial familiarity
- refresher

In-scope concepts:

- table / row / column mental model
- query shape
- `SELECT ... FROM`
- `WHERE`
- `ORDER BY`
- `LIMIT`
- `COUNT`, `SUM`, `AVG`
- `GROUP BY` with one grouping column
- composition of simple row-level and summary queries

Out of scope:

- joins
- subqueries
- window functions
- DDL / DML
- optimization
- rich learner runtime
- persistent learner memory
- multi-course curriculum generation

## v0 demo scenario

Use one ablated raw source pack and one gold/reference pack.

The prototype must:

1. ingest raw materials
2. build a draft graph
3. critique itself
4. auto-repair safe issues
5. ask a small number of high-value clarification questions
6. apply oracle answers
7. export a final package
8. compare pre/post clarification against gold

## Required outputs

- draft and final graph artifacts
- draft and final asset artifacts
- critique issue file
- clarification question file
- run trace
- export summary
- evaluation report

## Success criteria

A successful v0 run ends with all of the following:

- schema-valid outputs
- no broken references
- no illegal prerequisite cycles
- no blocking graph integrity issues
- every in-scope skill has at least one objective
- every core skill has mastery evidence
- every high-severity misconception has at least one remediation asset or stub
- materially fewer critique issues after one clarification round
- improved alignment to gold after oracle answers

## Non-goals

This repo is **not** trying to:

- replace expert review
- produce perfect pedagogy
- generate full courseware
- solve runtime lesson assembly
- personalize in real time
- support all SQL
- support every domain

## Operating assumptions

- one canonical source pack at a time
- one canonical sample table schema
- GPT-5.4 is the primary model assumption
- a human/oracle is available through YAML
- raw materials all refer to the same bounded domain
- traceability is more important than scale
- deterministic validation gates are required

## Key prototype choices

- module/function-based design, not autonomous multi-agent orchestration
- file-based artifacts, not a database
- deterministic validators for structure
- model-based extraction and critique synthesis
- one clarification round max
- text-first PDF support only
- stable IDs and explicit provenance

## What makes the prototype “real”

The repo should feel like a real systems prototype, not a prompt dump:

- explicit object model
- clear run artifacts
- deterministic integrity checks
- coverage counters
- critique taxonomy
- repeatable clarification harness
- gold comparison report
- clear separation between what is inferred, what is repaired, and what is escalated
