# Decisions

This file records design decisions for the prototype. Keep entries short and concrete.

---

## D-001 — Scope the repo to upstream ingestion only
**Status:** accepted

**Decision:** The repo builds the content-ingestion / learning-representation subsystem only. It does not implement the downstream adaptive tutoring runtime.

**Why:** Keeps the prototype bounded, testable, and aligned to the core systems question.

---

## D-002 — Single-table SQL only
**Status:** accepted

**Decision:** The domain is limited to single-table SQL basics: `SELECT`, `FROM`, `WHERE`, `ORDER BY`, `LIMIT`, `COUNT/SUM/AVG`, `GROUP BY`.

**Why:** This is enough to demonstrate graphing, critique, clarification, and evaluation without drifting into full SQL.

---

## D-003 — Module/function architecture over autonomous agents
**Status:** accepted

**Decision:** Use plain modules and functions. The words extractor, critic, question generator, and updater are role labels, not separate autonomous agent frameworks.

**Why:** Simpler to test, easier for Codex to implement, less ambiguity.

---

## D-004 — Deterministic validation is the structural source of truth
**Status:** accepted

**Decision:** Structural correctness is enforced with schemas, integrity checks, coverage counters, and export validation. Model outputs are advisory until validated.

**Why:** Prevents polished but wrong outputs.

---

## D-005 — One clarification round maximum
**Status:** accepted

**Decision:** v0 supports at most one oracle round.

**Why:** Forces the system to prioritize high-value questions and keeps the demo short.

---

## D-006 — File-based artifacts, no database
**Status:** accepted

**Decision:** All inputs, intermediate artifacts, and outputs are stored as JSON/YAML/Markdown files inside the repo and run directories.

**Why:** Easier inspection, diffing, and reproducibility.

---

## D-007 — Pydantic v2 + JSON Schema + Typer + pytest
**Status:** accepted

**Decision:** Use Pydantic for typed models, JSON Schema for artifact contracts, Typer for CLIs, and pytest for tests.

**Why:** Practical, common, and easy for Codex to extend.

---

## D-008 — PDF ingestion is text-only in v0
**Status:** accepted

**Decision:** Treat PDFs as pre-extracted text. No OCR or layout reconstruction in the main path.

**Why:** Keeps the prototype focused on pedagogical structuring, not document forensics.

---

## D-009 — Stable IDs from normalized names
**Status:** accepted

**Decision:** Generate IDs from normalized object names and deterministic suffixes for collisions.

**Why:** Needed for diffing, debugging, and reliable eval.

---

## D-010 — Asset stubs are allowed but limited
**Status:** accepted

**Decision:** Explanation, glossary, remediation, and simple check stubs may be auto-created. Exercises, mini-assessments, and mastery evidence must not be satisfied by stubs alone.

**Why:** Prevents fake completeness.

---

## D-011 — Gold pack never enters ingestion path
**Status:** accepted

**Decision:** Gold/reference artifacts are used only in evaluation, never in extraction, graph build, critique, or update.

**Why:** Keeps the evaluation honest.

---

## D-012 — No live SQL engine in v0
**Status:** accepted

**Decision:** Evidence and exercise quality are checked by schema/rubric alignment only. No query execution against a database.

**Why:** Valuable later, but not required to demonstrate the core ingestion loop.
