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
│   ├── faults/
│   │   ├── models.py
│   │   └── injector.py
│   └── validity/
│       ├── evidence.py
│       ├── estimator.py
│       └── dependency.py
└── tests/
    ├── test_artifact_registry.py
    ├── test_synthetic_workflow.py
    ├── test_fault_injection.py
    ├── test_validity_estimator.py
    └── test_dependency_validity.py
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
2. Synthetic workflow and seeded fault-injection scaffold — implemented and locally verified (18 tests).
3. Bayesian evidence-based validity baseline — implemented and locally verified (38 total tests at Phase 3).
4. Common-cause-aware dependency validity simulation — implemented; local verification pending.
5. Calibration, recovery planning, and benchmark evaluation.
6. Cost/reliability-constrained optimization and CIL integration.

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


## Phase 3 — Semantic validity baseline (implemented; local tests pending)

The first estimator is an explicit Bayesian evidence-updating baseline. It is not a trained model and its output is not claimed to be calibrated.

### Evidence record

Each EvidenceObservation records:
- evidence and verifier identifiers;
- verifier family and verification type;
- pass, fail, or inconclusive result;
- dependence group for likely shared error sources;
- assumed sensitivity and specificity;
- source artifact identifiers.

Sensitivity and specificity are explicit inputs. They must eventually be estimated on a separate labeled calibration split; they are not inferred from a verifier's natural-language confidence.

### Bayesian update

For a valid artifact state Z and observed evidence e:

~~~text
Posterior odds(valid | e) = Prior odds(valid) × LR(e)
LR(e) = P(e | valid) / P(e | invalid)
~~~

For a PASS observation, LR = sensitivity / (1 - specificity).
For a FAIL observation, LR = (1 - sensitivity) / specificity.
An INCONCLUSIVE observation has LR = 1 and does not change the prior.

### Correlated evidence handling

Evidence in the same dependence_group is not multiplied as if independent. The current conservative baseline retains only the observation with the largest absolute log-likelihood contribution in each group. Different groups are treated as conditionally independent. This is a transparent simplifying assumption, not a general solution to correlated evidence; it must be compared with alternative dependence models in later experiments.

The resulting ValidityAssessment can be converted into the artifact model's ValidityEstimate using to_artifact_estimate(). The stored assessment keeps calibrated=False.

### Current limitations

- No learned sensitivity/specificity profiles.
- No calibration or held-out predictive evaluation yet.
- No dependency-conditioned posterior propagation yet.
- No latent common-cause model yet.
- No recovery policy or optimizer yet.

Do not interpret the posterior as a task-success guarantee. The baseline is useful for testing evidence bookkeeping and transparent probability updates before introducing learned validity models.


## Phase 4 — Common-cause-aware dependency validity (implemented; local tests pending)

The dependency validity module estimates artifact invalidity over a directed
acyclic graph using reproducible Monte Carlo simulation.

### Three distinct sources of failure

1. **Residual direct risk:** an exogenous failure probability supplied per
   artifact. These risks are sampled independently across artifacts.
2. **Shared common causes:** one latent event is sampled once per simulation
   and can affect multiple artifacts. Conditional artifact effects are then
   sampled given that event.
3. **Dependency transmission:** each edge specifies the probability that an
   invalid prerequisite makes its dependent artifact invalid.

An edge is directed from prerequisite to dependent. Its parameter means
P(dependent fails through this edge | prerequisite is invalid). It is not a
claim that every dependency necessarily propagates failure.

### Outputs

The estimator returns:
- marginal invalidity and validity probability for each artifact;
- Monte Carlo standard error and an approximate 95% simulation interval;
- pairwise joint invalidity probabilities and failure correlations;
- seed, sample count, estimator version, and explicit assumptions.

The pairwise estimates make shared-cause dependence observable rather than
collapsing every artifact into independent marginal probabilities.

### Important assumptions and limitations

- Residual direct failures are independent across artifacts.
- Common-cause events are independently sampled from one another.
- Conditional artifact effects are independent given a common-cause event.
- Edge transmission trials are independent conditional on upstream failures
  and sampled causes.
- The Monte Carlo interval measures sampling error only. It does not measure
  model uncertainty, parameter uncertainty, or calibration error.
- The model is not yet learned from the synthetic fault-injection corpus.
- This module does not yet combine posterior evidence and dependency risk into
  a single calibrated joint model.

Use local/exogenous direct-risk inputs rather than already-propagated marginal
risk estimates; otherwise inherited dependency risk could be counted twice.
