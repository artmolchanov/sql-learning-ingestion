# tests

Testing strategy for the bounded SQL learning-ingestion prototype.

## Principles

1. Deterministic checks come first.
2. Small fixtures beat broad integration randomness.
3. Every non-trivial module should have at least one direct test.
4. Gold comparison is a testable artifact, not a manual impression.

## Test groups

### `test_models.py`
- Pydantic model validation
- enum validation
- required field failures
- schema round-trip sanity checks

### `test_graph_integrity.py`
- reference integrity
- duplicate ID detection
- prerequisite cycle detection
- coverage counters

### `test_ingest.py`
- source manifest loading
- text normalization
- chunk boundary logic
- deterministic chunk IDs

### `test_graph_build.py`
- seeded candidate set -> graph draft
- stable IDs
- dedupe behavior

### `test_critique.py`
- known ablations become issues
- noisy non-issues are not over-flagged

### `test_repair.py`
- safe repair rules only
- no unsupported structural drift

### `test_clarification.py`
- <= 5 questions
- high-severity unresolved issues become questions
- already-resolved issues do not

### `test_update.py`
- oracle answers patch the intended objects
- confidence changes are applied
- issue statuses close correctly

### `test_export.py`
- required artifact files exist
- export schema validity
- bundle summary consistency

### `test_eval.py`
- node/edge matching
- coverage metrics
- before/after improvement reporting

## Test fixture policy

Keep fixtures small and explicit.

Recommended fixture types:

- minimal valid graph
- graph with missing objective refs
- graph with cycle
- critique file with mixed severities
- question pack with redundant question case
- before/after oracle patch examples

## LLM-integration tests

Do not require live model calls in the default test suite.

If model-assisted tests are added later, mark them separately and make them opt-in.
