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
│   ├── graph/
│   │   └── __init__.py
│   ├── experiments/
│   │   ├── workflow.py
│   │   └── runner.py
│   └── faults/
│       ├── models.py
│       └── injector.py
└── tests/
    ├── test_artifact_registry.py
    ├── test_synthetic_workflow.py
    └── test_fault_injection.py
```

## Local setup

Use the existing backend environment (Python 3.12 and Pydantic v2):

```bash
cd backend
python -m pytest ../research/race/tests -q
```

The tests import the RACE source tree directly; no dependency on the CIL API server or an LLM provider is required.

## Implementation sequence

1. Artifact model and persistent registry — implemented and locally tested.
2. Synthetic workflow and seeded fault-injection scaffold — implemented; local tests pending.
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


## Phase 2 — Synthetic fault injection (implemented scaffold)

The current synthetic workflow contains ten artifact stages: requirements,
retrieval evidence, planning, schema, backend code, tool output, test suite,
verification report, execution state, and final result.

Supported single-fault types:
- Requirements corruption
- Retrieval contamination
- Planning error
- Schema error
- Code-generation defect
- Tool-output corruption
- Test-oracle defect
- Execution-state drift

Faults are selected and applied with a deterministic seed. Multiple distinct
fault types can be combined in one run. The generated payloads, selected fault
targets, and labels are reproducible for a fixed seed and fault list.

### Three separate impact sets

1. **Directly corrupted:** artifact(s) directly modified by the injector.
2. **Potentially affected:** all graph descendants, irrespective of semantic
   propagation.
3. **Actually invalid:** directly corrupted artifacts plus descendants reached
   through edges whose benchmark semantics declare invalidity propagation.

The propagation flags are explicit synthetic-oracle assumptions, not learned
probabilities or claims about all real software workflows. They must be
validated and varied in later benchmark design. A dependency edge alone does
not imply semantic invalidity.

### Ground-truth isolation and output

The experiment record keeps three distinct views:
- agent_view: artifact IDs, stage, observed payload, and dependencies only.
- manifest: seed, fault types/targets, and potentially affected artifacts.
- oracle: evaluator-only direct-corruption and actual-invalidity labels.

Persist them separately with write_experiment_record(record, output_dir).
Only provide the generated agent_view.json to an agent; do not place
manifest.json or oracle_labels.json in the agent's context.

Example from the repository root (with the backend virtual environment active):

~~~bash
cd backend
python - <<'PY'
from race.experiments.runner import run_synthetic_experiment, write_experiment_record
from race.faults.models import FaultType

record = run_synthetic_experiment(
    seed=42,
    fault_types=[
        FaultType.RETRIEVAL_CONTAMINATION,
        FaultType.TOOL_OUTPUT_CORRUPTION,
    ],
)
paths = write_experiment_record(record, "../research/race/outputs")
print(paths)
PY
~~~

Run all RACE tests:

~~~bash
cd backend
python -m pytest ../research/race/tests -v
~~~

The scaffold is not yet a benchmark result. It does not contain a learned
validity estimator, agent-facing recovery policy, empirical fault rates,
calibrated probabilities, or measured recovery-cost improvements.
