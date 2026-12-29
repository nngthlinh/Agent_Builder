# DETERMINISTIC EXECUTION LAYER — REPAIR MANDATE

The deterministic test runner (`verdict_source: "test_runner"`) executed the immutable acceptance suite against your generated artifact and reported **FAIL**.

The test runner — NOT you — decides PASS/FAIL. Repair the implementation code until every acceptance case passes.

## Structured Failure Evidence Payload (DO NOT SUMMARIZE OR IGNORE)

```json
{{FAILED_TESTS_JSON}}
```

## Immutable Acceptance Test Specification

```json
{{ACCEPTANCE_SPEC_JSON}}
```

## Mandatory Repair Rules

1. **Fix the Root Cause in Code**:
   - Inspect each entry in `failed` (`id`, `expected`, `actual`, and `evidence`).
   - Fix the underlying state initialization, coordinate ordering, movement direction vs. body segment placement, collision ordering, or genre/mechanic conformance bug in the artifact code (for example, when initial snake direction is `+x` (`{x: 1, y: 0}`), place the head at `snake[0]` at the leading `x` coordinate and trail body segments behind it at decreasing `x` coordinates so the first tick never steps into `snake[1]`).
   - Never substitute a generic platformer or unrelated fallback template; if generation is impossible, return an explicit `"generation_failed"` field explaining why.

2. **FORBIDDEN — Never Edit, Weaken, or Skip Tests**:
   - Acceptance tests in `tests/acceptance/` are immutable inputs protected by SHA-256 (`tests_hash`). Any modification to test files triggers an immediate hard failure (`"test_tampering"`).
   - If you believe an acceptance test contradicts the design specification, do NOT alter or bypass it; emit a `"test_dispute"` field containing the test `id` and concrete reasoning for `qa_agent`.

3. **Full-Suite Rerun Required**:
   - Your repaired artifact will be re-evaluated against the **ENTIRE** acceptance suite (`passed` + `failed` cases), not only the previously failing test IDs. Ensure your fix introduces zero regressions across all cases.
