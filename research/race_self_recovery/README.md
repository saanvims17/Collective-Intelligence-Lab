# RACE Self-Recovery Research

**Working title:** Detect, Diagnose and Recover: State-Aware Failure Detection and Recovery for Multi-Agent LLM Systems

**Status:** Initial scaffold; offline validation only; no benchmark results claimed.

This is an isolated research track. It does not modify the historical architecture-switching study in research/runtime_architecture_switching/ or the separate collective error-dependence study in research/agent_reliability_v1/.

## Model policy
All model-backed calls use local Ollama **qwen3.5:9b only**. The client permits loopback endpoints only, verifies the configured model tag and pinned digest, records Ollama token counts, and never automatically retries an ambiguous post-dispatch failure. No hosted model or provider fallback is implemented.

Failure detection, diagnosis, recovery selection and metrics are deterministic Python components in the initial baseline. Qwen performs agent task execution; it is not the sole judge of its own correctness.

## Offline quick start
Python 3.12 is recommended.

~~~bash
cd research/race_self_recovery
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
python scripts/validate_offline.py
~~~

These commands run tests and synthetic checks only; they do not contact Ollama.

## Optional real τ-bench airline environment smoke test

This check installs τ-bench 2.0.0 from upstream commit `9daa383b5fe51615248e320759c86a9e100ba5fa` (see `requirements-tau2-smoke.txt`) in a separate environment. The C3/C4 native adapters target this exact source revision. It constructs two real airline environments and compares their initial database hashes. It does not create an agent, user simulator, tool call, or model request.

~~~bash
python3.12 -m venv .venv-tau2-smoke
source .venv-tau2-smoke/bin/activate
python -m pip install -e ".[dev]"
python -m pip install -r requirements-tau2-smoke.txt
python scripts/validate_tau2_airline.py --task-id 0
~~~

Expected success marker: `TAU2_AIRLINE_ENVIRONMENT_SMOKE_OK`. This is an optional integration check, separate from the normal offline test suite.

## Read-only local Qwen check
Start Ollama separately, then run:

~~~bash
python -m race_recovery.cli check-model --config configs/qwen_local.json
~~~

This checks version, installed model tag and digest. It does not generate text.

## Live inference boundary
The run command requires an explicit flag and an experiment config whose status is APPROVED:

~~~bash
python -m race_recovery.cli run --config configs/qwen_local.json --experiment-config configs/experiment_draft.json --tasks data/tasks.example.jsonl --confirm-live-inference
~~~

The committed experiment config is deliberately DRAFT_NOT_APPROVED, has no sample size and will refuse generation. The example task is illustrative, not a benchmark. Do not run benchmark inference until the dataset, split, failure injection, resource ceilings, prompts, validated preflight and evaluation protocol are frozen and live inference is explicitly approved.

## Dry-run trial matrix and artifact manifests

The condition planner can build deterministic paired C0-C4 assignments without model or benchmark execution. The artifact store can persist that plan as a content-addressed run directory:

~~~python
from pathlib import Path
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix
from race_recovery.artifact_store import write_dry_run_manifest

# Supply only protocol-frozen TrialConfig objects and explicit trial units.
matrix = build_trial_matrix(trial_units)
paths = write_dry_run_manifest(matrix, Path("data/experiment_artifacts"))
print(paths["manifest"])
~~~

The persisted envelope includes the exact dry-run matrix, its SHA-256 digest, and deterministic future paths for each trial's trace, journal and outcome. Those future files are not created by planning. The manifest writer accepts only `DRY_RUN_ONLY` matrices with `inference_authorized: false`, uses exclusive creation, and refuses to overwrite an existing content-addressed run directory. A partial write is preserved for inspection rather than silently deleted or retried.

This is an artifact-layout and manifest-persistence layer only. It is not an execution runner, does not reserve or create trace/journal files, and does not authorize Qwen inference.

## Offline protocol preflight

A metadata-only preflight checks the proposed freeze record, local Qwen settings,
task-population eligibility manifest, condition set, outcomes, statistical
plan, and runtime record. It does not contact Ollama or authorize inference:

~~~bash
race-recovery preflight \
  --experiment-config configs/experiment_draft.json \
  --config configs/qwen_local.json \
  --task-manifest configs/task_population_manifest.json
~~~

The task manifest is not yet frozen or supplied. The current draft is expected
to return `BLOCKED`. A clean result is only `READY_FOR_HUMAN_REVIEW`, with
`inference_authorized: false`; explicit approval remains a separate gate.
See `docs/PREFLIGHT_MANIFEST_SCHEMA.md` for the required manifest contract.

## Task-population and assurance outcomes

The current static census identifies seven reference-cancellation candidates in
`airline_50` (Tasks 7, 14, 19, 23, 29, 39 and 42). The current scripted
feasibility fixtures are Tasks 19, 39 and 42; this is not a frozen confirmatory
population or a powered sample. See
`docs/AIRLINE_TASK_POPULATION_TRIAGE.md` for the reconciled dispositions.

Runtime-assurance outcomes now have explicit offline definitions and
denominator-safe summaries in `race_recovery.assurance_metrics`. See
`docs/RUNTIME_ASSURANCE_OUTCOME_SPEC.md`. These metrics require adjudicated
trial facts and do not themselves establish provenance truth or task success.

A read-only artifact adapter now reconstructs these metrics from a persisted
assignment manifest plus each trial's journal and adjudicated `outcome.json`:

~~~bash
race-recovery summarize-assurance /path/to/run-<id>/manifest.json
~~~

The assignment manifest defines the denominator; missing/corrupt trial files
remain counted as failures. See `docs/ASSURANCE_ARTIFACT_SCHEMA.md`. The native
`run_tau2_simulation` lifecycle can now emit an outcome artifact when given a
trial ID and outcome path. It records native evaluator reward/task success and
measured model calls, shared tool dispatches, and τ-bench's own `step_count`.
Agent and user must share the exact same model budget. Unsafe-side-effect labels,
provenance and safe-action adjudication remain unset until independently
reviewed; the runner does not infer them. No inference is authorized by the
artifact tooling itself.

A separate read-only adapter reconstructs native task success, per-condition
summaries and the paired C4-minus-C3 task-success difference from the same
manifest and outcome files:

~~~bash
race-recovery summarize-trials /path/to/run-<id>/manifest.json
~~~

Missing or malformed outcome files remain in the assigned denominator as
incomplete trials. Unknown safety adjudications are explicitly counted and
reported with an upper-bound rate assuming all unknowns were unsafe; they are
never silently treated as safe. The C3/C4 comparison validates pair identity,
task, replicate and seed before computing the paired difference.


## C3/C4 observer parity and persistence isolation

The native reconciliation observer emits lifecycle records as well as reading
the benchmark environment. C3 and C4 therefore use separate observer instances
of the same implementation, sharing the exact environment and benchmark
tool-budget objects. Each instance writes only to its own condition sink:
C3's independent `BaselineTrace` or C4's durable execution journal. The
`BaselineTrace` uses a separate JSONL record shape and has no import dependency
on `ExecutionJournal`, RACE policy, or RACE journal analysis. It is append-only
and exclusive-create, but deliberately does not claim write-ahead or fsync-backed
crash durability. The adapter parity assertion checks implementation type,
shared environment/budget identity, and sink ownership. Sharing one observer
instance is rejected because it would couple the independent baseline to RACE
persistence.

The local Qwen client, τ-bench agent adapter, and user-simulator adapter accept
an append-capable event sink, allowing C3 model-call lifecycle events to remain
in its independent trace. The C3 native adapter is implemented in
`tau_bench_c3.py`: it subclasses the native half-duplex Orchestrator, uses its
own BaselineTrace and a separate observer instance, and never imports or writes
the RACE ExecutionJournal. The shared runner exposes this path through
`run_tau2_c3_simulation`; C4 continues to use the journaled native adapter.

## Deterministic paired-decision harness

A synthetic controller-parity harness now models one ambiguous mutation dispatch,
one read-only observation, and the resulting C3/C4 decisions. It sends the
same immutable dispatch-bound verification evidence to both controllers and
asserts identical safe-action decisions. Tests verify exactly one synthetic
dispatch and one observation, including verified, not-verified, and
inconclusive outcomes. The harness cannot create model clients and reports
`inference_authorized=false`.

This harness is deliberately limited to comparing controller decisions on
shared synthetic evidence. It is not two independent benchmark trials, does
not exercise native τ-bench lifecycle, does not prove observer/tool-budget
parity across real condition runs, and does not emit trial outcome artifacts.
Those integrations remain separate gates.

## C3/C4 deterministic recovery controllers

The condition-specific controller layer now has two separate implementations:
C3 applies a minimal independent verify-then-continue/stop rule, while C4
routes verified evidence through the RACE recovery policy and records the
decision in its durable journal. Both consume the same dispatch-bound
verification record shape and enforce identical safe outcomes: continue only
when the mutation postcondition is verified and the task is non-critical with
resources remaining; otherwise stop. Neither controller can retry a mutation.

The C3 independent controller and C4 RACE controller are now invoked at the
native ambiguous `cancel_reservation` outcome boundary. Both receive the
dispatch-bound verification result from one read-only post-outcome observation;
both stop when the result is not verified, critical, or out of model budget.
C3 records its decision to BaselineTrace; C4 records its decision to the RACE
journal. Neither controller retries the cancellation mutation. If the environment raises after dispatch, the adapter converts the ambiguous outcome into a native error ToolMessage after reconciliation: verified outcomes may continue the dialogue, while unverified/inconclusive outcomes stop and reject any remaining bundled calls without dispatch. Deterministic fake-environment tests cover returned-error and raised-exception paths.

This integration is deliberately scoped to the study's airline cancellation
operation. It is not yet a general recovery dispatcher for arbitrary tools or
fault classes, and it does not authorize benchmark trials.

## Paired native C3/C4 boundary parity test

`tests/test_native_condition_parity.py` exercises both native condition-specific
`_execute_tool_calls` implementations against separate but identically initialized
deterministic airline environments. For each paired scenario, it checks one
cancellation mutation dispatch, one pre-mutation read, one post-outcome read,
identical benchmark tool-call consumption, the same verification classification,
and the same continue/stop decision. Scenarios cover returned ambiguous tool
errors and exceptions after dispatch, with both successful and unsuccessful
state transitions. The test confirms that C3 and C4 use their own persistence
formats while observing equivalent evidence and resource opportunities.

This is a native adapter boundary integration test, not a complete paired
τ-bench simulation: it does not execute the full agent/user dialogue, inject a
fault through the frozen experiment protocol, or compare final evaluator and
outcome artifacts. Those remain separate gates.

## Pinned native C3/C4 matched fault-world smoke

`scripts/compare_tau2_task19_native_c3_c4_smoke.py` applies controlled
response-loss injection at the pinned native airline environment's
`get_response` boundary and runs both actual native adapters. It constructs
fresh task-19 environments for each condition and each hidden world:
(1) native cancellation commits before the response is lost; (2) the response
is lost before the native mutation is invoked. Both worlds expose the same
timeout-like tool error to the adapter. The script checks one attempted
mutation, one pre-mutation read, one post-outcome read, equivalent verification
and CONTINUE/STOP decisions, and matching benchmark tool-call consumption.

This is still a mutation-boundary smoke, not a full task-19 agent/user dialogue
or confirmatory trial. It uses no Qwen or hosted model calls. Its minimal
`NoInferenceParticipant` satisfies the pinned native orchestrator's constructor
interface and deliberately raises if message generation is ever attempted. Run it only in the
separate τ-bench checkout at the exact pinned commit, with the research package
installed in the active environment:

```bash
TAU2_SOURCE_DIR="$HOME/Desktop/tau2-bench-source" \
  python scripts/compare_tau2_task19_native_c3_c4_smoke.py
```

A follow-on full-lifecycle smoke is provided by
`scripts/compare_tau2_task19_native_c3_c4_lifecycle_smoke.py`. It runs the
pinned native `Orchestrator.run()` lifecycle (initialize, alternating
participant turns, tool execution, termination, and finalization) with
deterministic scripted participants that cannot call a model. It then invokes
the native deterministic evaluator and writes one outcome artifact per
condition/world. It checks C3/C4 parity for termination, evaluator reward,
task-success label, message count, and measured tool/model budgets. The
committed-response-loss world must complete the scripted dialogue; the
non-committed world must stop after verification and receive the native
premature-termination reward. This is a lifecycle plumbing smoke only:
scripted participant behavior is not benchmark agent performance.

The faulted trajectory's tool result intentionally differs from a clean
reference trajectory. For Task 19, the evaluator now uses a task-specific
no-replay snapshot path: it compares the live post-intervention environment
against an isolated gold environment constructed from the task's evaluator
criteria, without replaying the mutating trajectory against either the live
trial environment or a reconstructed predicted environment. The lifecycle
smoke asserts the evaluator metadata (`task19_live_snapshot_no_replay`),
isolated gold-environment identity, and `trajectory_replayed=false`. Other
tasks retain the existing deterministic evaluator path. This narrow Task-19
adapter is not yet a general solution for replay-sensitive tasks; each
additional task requires its own evaluator-compatibility audit. Artifacts are
retained in a temporary directory printed by the script, or in a caller-supplied
new directory:

```bash
TAU2_SOURCE_DIR="$HOME/Desktop/tau2-bench-source" \
  python scripts/compare_tau2_task19_native_c3_c4_lifecycle_smoke.py
```

To retain artifacts at a chosen location, append
`--output-dir /path/to/new-smoke-directory`. The target directory must not
already exist. No Qwen/hosted inference or confirmatory trial is performed.

The earlier `compare_tau2_task19_c3_c4_smoke.py` compares the older standalone
verify-before-retry baseline with C4; it should not be substituted for this
newer native-adapter parity smoke when assessing the C3/C4 orchestrator paths.

## C3/C4 adapter parity contract

A construction-time binding contract now defines the dependencies required by
the two primary comparison arms. C3 and C4 must share the exact same model
budget, benchmark tool budget, read-only observer, evidence provider, mutation
dispatcher, and step ceiling. They must use distinct controller objects and
distinct persistence sinks: a baseline trace for C3 and the durable RACE
journal for C4. Mutation replay is rejected for both.

This is a construction-time dependency contract, not a live adapter or
dispatcher. It does not create clients, inject faults, run full benchmark
simulations, or authorize inference. The independent C3 verifier/controller,
RACE C4 runtime, and deterministic native boundary integration tests are now
implemented; full-run fault-injection, evaluation, and artifact parity remain
unproven.

## Condition routing boundary

The condition registry now resolves each C0-C4 assignment to a distinct executor key and an explicit capability contract. This is intentionally a **route-only** layer: it returns `execution_authorized: false` and never creates a Qwen client, environment, fault, or benchmark run. In particular, C3 routes to an independent verify-before-retry baseline while C4 routes to the RACE runtime-assurance implementation; their required observation/evidence capabilities are aligned, but only C4 requires the durable RACE journal.

The native C3 and C4 orchestrator paths and their deterministic
ambiguous-cancellation boundary parity tests now exist, but the route-only
condition registry is still not a live trial dispatcher. Remaining gates
include verifying the pinned τ-bench installation on the experiment host,
proving parity through the actual frozen fault-injection path and complete
native agent/user lifecycle, comparing evaluator and outcome artifacts,
reconciling resource accounting across complete runs, and completing the
broader task-population census and protocol freeze. The non-idempotent cancellation operation remains
non-replayable in every condition.

## Structure
- src/race_recovery/models.py: typed observable state, failure and recovery records.
- ollama.py: local-only Qwen client; supports optional Ollama-compatible tool schemas.
- baseline_trace.py: independent append-only JSONL persistence sink for C3; no RACE journal dependency.
- tau_bench_adapter.py: optional, lazy-imported τ-bench half-duplex agent bridge and C4 native orchestrator instrumentation.
- tau_bench_c3.py: independent C3 native orchestrator; BaselineTrace persistence and direct verify-then-continue/stop controller.
- tau_bench_user.py: optional τ-bench UserSimulator subclass that preserves native scenario prompt/state handling while routing user turns through local Qwen, with user-tool support, a hard turn ceiling, and shared budget/journal injection.
- tau_bench_runner.py: shared native lifecycle/evaluation runner with a separate C3 entry point.
- tau_bench_evaluator.py: evaluator-only bridge to native deterministic τ-bench scoring. It uses substring communication scoring, rejects NL-assertion LLM judging, supports half-duplex only, and journals evaluation boundaries.
- tau_bench_environment.py: fresh-instance environment factory, including a lazy native τ-bench English-airline constructor. Every replicate is initialized once from task initial state, with strict replay and agent/user database fingerprints; restore constructs a new instance and leaves the old one intact. It rejects initial user DB payloads when the selected environment has no user toolkit.
- orchestrator.py: sequential fail-stop Qwen agent dispatch and Qwen aggregation. Sequential dispatch is intentional: after an ambiguous post-dispatch failure, no later agent or aggregator request is sent.
- detector.py: deterministic initial failure detectors.
- diagnosis.py: failure classification.
- policy.py: auditable state-aware recovery selection.
- checkpoint.py: immutable hash-verified checkpoints.
- recovery.py: workflow execution behind an environment adapter.
- failure_injection.py: deterministic synthetic fault injection.
- metrics.py: detection and recovery metrics.
- dataset.py: JSONL loader with agent/evaluator separation.
- cli.py: read-only model check and explicitly gated inference.
- tests/: offline unit tests.

## Execution safety note
Agent calls are currently dispatched sequentially, not concurrently. This sacrifices throughput to make the fail-stop guarantee enforceable: if a request fails ambiguously, the orchestrator does not dispatch later agents or the aggregator. Calls already dispatched cannot be cancelled reliably. A future concurrent mode would require a separately specified and tested in-flight cancellation/resource protocol before it can be used in experiments.

## Resource-budget semantics
The current CLI path reserves the worst-case allowance for exactly `agent_count + 1` calls (one per agent plus one aggregator). The optional τ-bench user adapter is not yet wired into that CLI preflight. When using it manually, the caller must pass the same task-level `ResourceBudget` to the agent and user simulator, and set `max_calls` to cover all agent, aggregator, and maximum user-simulator turns. The approved per-task input/output ceilings must cover the sum of all per-call ceilings; otherwise budget construction refuses the run. Each call consumes one reservation before its HTTP request is sent. Ollama's `num_predict` bounds generated output, and reported input/output token counts are checked against per-call and total limits after the response. The HTTP request-byte ceiling is enforced before dispatch.

**Important input-token limitation:** the current client does not use a verified Qwen tokenizer before dispatch. Therefore the input-token ceiling is a reserved worst-case allowance and a post-response validation, not an exact pre-dispatch token-count guarantee. Do not describe it as exact input-token enforcement until a tokenizer matching the pinned model is integrated and validated. Ambiguous transport failures consume their call reservation and halt the task; there is no automatic retry.

## Failed-run artifact preservation
If an Ollama call raises an ambiguous \`OllamaError\`, the orchestrator raises a \`TaskExecutionFailure\` carrying all successfully completed agent outputs, their observable events, the failed stage/agent, evidence references and the resource-budget snapshot. The CLI appends a \`FAILED_OR_UNKNOWN\` JSONL record to the run file, flushes it and calls \`fsync\` before halting. The failed call is not retried and the artifact is not overwritten. This protects failures that return control to the Python process; abrupt process termination or machine failure before the failure handler runs is not yet covered by a per-event write-ahead journal.

## Write-ahead journal and crash inspection
Each task replicate receives a separate, exclusive-create JSONL journal. The journal writes and \`fsync\`s a \`request_dispatching\` record immediately before the Ollama POST, then records either \`request_response_received\` or \`request_outcome_unknown\`. Successful agent/aggregator events and task terminal states are also appended and synced. The journal file's parent directory is synced on creation. No prompts or raw model response bodies are copied into the journal; it stores call labels, request byte size, token counts and event metadata.

After an abrupt process or machine interruption, inspect a journal without modifying it:
\`\`\`bash
race-recovery inspect-journal data/runs/journal_<id>.jsonl
\`\`\`
A dispatch record without a matching response/unknown terminal record is reported as an unresolved dispatch and must be treated as an unknown outcome. A journal with no task-level terminal event is also marked interrupted, even if all HTTP responses were received (for example, a crash during local validation or aggregation). Malformed, truncated, or sequence-gapped JSONL is reported as corruption; the original journal is never repaired or overwritten automatically. This is a local filesystem durability mechanism, not a guarantee against storage hardware failure or filesystem corruption.

## τ-bench tool execution journal
The optional adapter wraps τ-bench's native half-duplex orchestrator without replacing its environment or tool implementations. Before each tool call, it writes a durable dispatch record containing the call ID, tool name, requestor, mutability classification and a hash of the arguments. After the native environment returns, it records the error/status fields and a hash of the response. Raw tool arguments and outputs are not copied into the journal. A returned tool error is not evidence that a mutating operation had no effect; an exception escaping the tool boundary is recorded as an unknown outcome.

## Ambiguous mutation reconciliation smokes

The optional native τ-bench integration includes controlled fault-injection smokes for:
- Airline `cancel_reservation`: verify cancelled status and zero net payment-history balance per payment ID.
- Retail `cancel_pending_order`: verify cancelled status and exactly one refund-ledger entry matching each original payment entry. This verifies the benchmark ledger only; it does not establish external card-network settlement.

Run the retail smoke only after the retail benchmark data is present. The source checkout does not include the dataset files. Download the fixed MIT-licensed data snapshot used by this smoke (revision 3686004f833de0920a5675ca3126e78e0632ee62):

~~~bash
python -m pip install -U huggingface_hub
hf download HuggingFaceH4/tau2-bench-data --repo-type dataset --revision 3686004f833de0920a5675ca3126e78e0632ee62 --local-dir "$TAU2_SOURCE_DIR/data/tau2"
export TAU2_DATA_DIR="$TAU2_SOURCE_DIR/data"
~~~

Then run the controls:

~~~bash
python scripts/validate_tau2_ambiguous_cancel.py
python scripts/validate_tau2_inconclusive_cancel.py
python scripts/validate_tau2_ambiguous_retail_refund.py
~~~

These are scripted native fault-injection checks, not Qwen inference or benchmark trials. The retail positive control uses task 16's packaged database and the native `cancel_pending_order` / `get_order_details` tools. A lost mutation response is followed by one read-only observation; no mutation retry is issued.

The local user simulator now preserves τ-bench's native scenario prompt construction, user state, role-flipped conversation history, stop/transfer/out-of-scope messages, and user-side tool-call semantics. Every generated user turn uses the pinned local Qwen client and the supplied shared budget and journal; `max_user_turns` provides a hard per-task ceiling. The simulator does not retry a failed or ambiguous generation.

The fresh-environment factory constructs a new native environment for each replicate, calls `set_state()` exactly once with the task's initialization data/actions/message history, uses strict replay, and records agent/user database hashes. `restore()` creates a new environment rather than attempting an in-place rollback; the old instance is retained for forensic inspection. Hash comparison detects subsequent database changes relative to the initialized baseline. The factory retains references to issued environment objects so object-identity checks cannot be defeated by Python object-ID reuse. This is initial-state reconstruction only, not arbitrary mid-task checkpoint restoration.\n\nThis remains an adapter, not a complete benchmark runner. It does not implement the task builder, arbitrary event-boundary checkpoint restore, or automatic multi-turn resource preflight. The current CLI does not instantiate the τ-bench simulator, evaluator or environment factory. No real τ-bench dependency install or end-to-end environment run has been performed; tests use stub τ-bench classes and mocked Qwen responses.

## Limitations
Detectors are an initial rule-based baseline, not validated. Recovery adapters require benchmark-specific environment integration. No τ-bench or MuSiQue tasks are bundled. Example tasks are synthetic fixtures. No experiment has been run and no improvement is claimed.

## Guardrails
Never expose evaluator labels to agents. Store observable state only, not hidden chain-of-thought. Preserve raw traces and failures. Distinguish injected from natural failures. Do not blindly retry non-idempotent or uncertain external operations. Verify recovery against task/environment criteria. Report false positives, false negatives, recovery-induced harm and resource overhead. Repeated trials on one task are not independent tasks.
