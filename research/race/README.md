# RACE — Recoverability-Aware Computation and Execution

**Status:** Initial implementation foundation. No empirical results or validated novelty claims are asserted.

RACE is a separate research track within CIL. It studies how an autonomous software-engineering system can preserve trustworthy intermediate work, selectively verify or recompute affected artifacts, and allocate execution/recovery resources subject to a target probability of task success.

## Research question

Can an autonomous system reduce the expected cost of execution and recovery by estimating artifact validity, reasoning over typed dependencies and provenance, and jointly selecting preserve, verify, recompute, rollback, or compensate actions while maintaining a specified final-success reliability target?

## Scope boundary

RACE is separate from `research/runtime_architecture_switching/`. That track's files, benchmark design, checkpoint implementation, and claims must remain unchanged. RACE may later compare or interoperate with its checkpoint mechanisms, but must not silently merge the two research questions.

## Initial implementation milestone

The first milestone provides:
- A typed artifact model with provenance, dependency references, verification evidence, and separate validity estimates.
- A persistent SQLite artifact registry.
- Typed dependency edges and cycle-safe graph operations.
- Unit tests for persistence, dependency integrity, graph traversal, and cycle rejection.

The registry stores artifact metadata and a content locator/digest. It does not store arbitrary large artifact payloads by default.

## Repository layout

```text
research/race/
├── README.md
├── research_problem.md
├── architecture.md
├── src/race/
│   ├── __init__.py
│   ├── artifacts/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   └── registry.py
│   └── graph/
│       └── __init__.py
└── tests/
    └── test_artifact_registry.py
```

## Local setup

Use the existing backend environment (Python 3.12 and Pydantic v2):

```bash
cd backend
python -m pytest ../research/race/tests -q
```

The tests import the RACE source tree directly; no dependency on the CIL API server or an LLM provider is required.

## Implementation sequence

1. Artifact model and persistent registry — current milestone.
2. Typed execution dependency graph and fault-injection ground truth.
3. Validity estimation and calibration.
4. Selective recovery planning.
5. Cost/reliability-constrained optimization.
6. CIL execution integration and benchmark evaluation.

## Research integrity

- Distinguish proposed mechanisms from implemented mechanisms and empirical findings.
- Do not claim novelty until the adjacent-literature audit is complete.
- Do not treat graph reachability as proof of semantic invalidity.
- Do not treat a verifier's confidence as a calibrated probability without calibration evidence.
- Keep gold labels and evaluator-only annotations out of agent-visible artifacts.
- Store observable execution state; do not require hidden chain-of-thought.
- Preserve raw experimental records and record configuration/version information.
