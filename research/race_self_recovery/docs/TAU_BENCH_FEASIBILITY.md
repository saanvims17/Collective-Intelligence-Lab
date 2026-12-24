# τ-bench 2.0 Feasibility Assessment

**Status:** Source review complete; offline agent, user-simulator, tool-journal, deterministic evaluator, fresh-instance environment and native lifecycle adapters implemented. The pinned τ-bench 2.0 airline environment smoke and no-inference native lifecycle smoke both passed locally on 2026-12-24. Ambiguous-mutation reconciliation still needs a controlled native-runtime test; no benchmark experiment has been run.
**Reviewed:** 2026-12-24
**Candidate:** Official `text-v1` benchmark, initially English airline cell.

## Decision

τ-bench 2.0 is a strong candidate for the stateful tool-use portion of RACE, but it is **not a drop-in dataset adapter** for the current RACE runner. Proceed with a small, offline integration spike before selecting task IDs or freezing an experiment protocol.

Keep the current synthetic/offline RACE path unchanged. Do not run model inference as part of this assessment.

## Verified facts

- The upstream repository is MIT-licensed and publishes τ-bench 2.0.
- The `text-v1` manifest pins task subsets and binding revisions. It covers six languages (English, Spanish, Portuguese, Hindi, Chinese and Korean) across airline, retail and telecom. Each language/domain cell contains 50 frozen tasks; the complete frame is 900 task calls at one trial.
- τ-bench text agents implement the `HalfDuplexAgent` contract: initialize state and generate the next assistant message from a user/tool message. The environment supplies tool definitions and a domain policy.
- Task evaluation can include database end-state, environment assertions, communication and natural-language assertions. The final reward is the product of the components selected by each task's `reward_basis`.
- `evaluation_criteria.actions` is generally a reference trajectory used to derive the target database state; it is not necessarily the only valid agent trajectory. It becomes a hard action-match requirement only when `ACTION` is in `reward_basis`.
- The default semantic communication scorer uses an LLM judge. A substring scorer is available, but that is a scoring-method change and must be declared rather than presented as official-default scoring.
- τ-bench's core package requires Python `>=3.12,<3.14`, which is compatible with this project's Python `>=3.12,<3.13` constraint. It depends on LiteLLM and Pydantic `>=2.12`; dependency resolution and lock compatibility still need an isolated install test.

## Compatibility with RACE constraints

### Local-only Qwen

A custom τ-bench `HalfDuplexAgent` can be implemented around RACE's `LocalQwenClient`, but the default τ-bench LLM user simulator and default semantic communication judge also make model calls. They cannot be left at hosted-provider defaults under the RACE local-only rule.

Before any run, the integration must ensure every model-backed component is explicitly routed to the pinned local Qwen model or replaced by a documented deterministic component. No provider fallback is permitted. Any local Qwen user-simulator calls and judge calls must be included in the resource budget and execution journal.

### Agent and orchestrator mismatch

The current RACE runner performs three sequential evidence-answering agent calls followed by one aggregator call. It does not implement τ-bench's multi-turn conversational protocol, tool-call message types, tool dispatch, or stateful environment interaction.

A valid integration therefore needs a benchmark-facing adapter that:
1. Implements the τ-bench half-duplex agent interface.
2. Converts τ-bench user/tool messages and tool schemas into the local Qwen request format.
3. Converts Qwen tool-call outputs back into τ-bench assistant messages.
4. Routes all tool execution through the τ-bench environment.
5. Preserves RACE event, budget and journal records across every turn and sub-agent call.
6. Fails closed on ambiguous dispatch outcomes; it must not silently use τ-bench's generic retry/resume behavior for an uncertain non-idempotent action.

The current four-call-per-task reservation is not valid for multi-turn τ-bench tasks. A new bound must account for the maximum conversation turns, any user-simulator generations, and all RACE sub-agent/aggregation calls.

### Evaluation boundary

The adapter must keep task instructions and permitted environment tools agent-visible, while keeping task evaluation criteria, reference actions, target database state, and evaluator labels outside agent prompts. Evaluator access must be separate from the agent adapter.

For a first local-only smoke test, a deterministic communication scorer may avoid a hosted judge, but its results must be labelled as a modified evaluation protocol. Do not claim leaderboard or official-default score parity unless the official scorer configuration is reproduced.

### Reset and recovery

The upstream English-airline `get_environment()` constructor creates a fresh `FlightDB` from the packaged database when no DB is supplied; if a DB is supplied, it deep-copies it before building `AirlineTools`. The RACE adapter exposes this constructor lazily through `build_tau2_airline_environment_factory()`. Each call builds a new native environment, then invokes `set_state()` once with the task's initial data/actions/history and strict replay. Agent and user DB hashes are captured for subsequent state-change checks. Airline's constructor does not supply a user toolkit, so the adapter rejects task initial state containing `user_data` rather than silently dropping it or failing midway through replay. The user ran the pinned 2.0.0 environment smoke for task `0`: two distinct instances had the same initial agent DB hash (`124e39a664b56402bcd09cb8a6a9cece6acb8462337c969799d5658e3250f263`), no user DB, and zero model/tool calls. The smoke script inspected the real toolkit's declared tool types and `mutates_state` metadata without invoking any tool.

This is fresh initial-state reconstruction, not arbitrary mid-task rollback. The factory's standard CI tests use mocked τ-bench objects. A separately pinned dependency file and `scripts/validate_tau2_airline.py` provide a real-constructor smoke check; the user ran it successfully on 2026-12-24. RACE still needs explicit tests for:
- a fresh environment per task replicate;
- deterministic reset to the same initial state;
- checkpoint/restore or reconstruction at a selected event boundary;
- replay safety for read-only versus mutating tools;
- evaluation against the benchmark's untouched evaluator state.

Do not assume that a generic environment reset is equivalent to a safe mid-task rollback.

## Recommended first slice

Candidate only; do not freeze until the integration spike verifies task complexity and tool coverage:

- Benchmark: `text-v1`
- Language: `en`
- Domain: `airline`
- Task population: the 50 frozen English-airline tasks
- Initial engineering smoke: one task, offline/mock transport only
- First model-backed pilot: not authorized by this document

Airline is a proposed first slice because it provides stateful tool interactions and database-backed outcomes. The exact task IDs should be selected only after inspecting the frozen task set and classifying tool operations, mutability, expected turns and recovery-relevant failure opportunities. Avoid choosing tasks based on model performance.

## Integration gate (must pass before protocol approval)

- [ ] Pin upstream τ-bench version/tag and verify the exact source revision and benchmark manifest hashes.
- [ ] Isolated dependency-resolution test; do not alter the existing RACE environment yet.
- [ ] Implement and unit-test the half-duplex agent/tool-call adapter with a fake Qwen transport.
- [ ] Implement a local-only user simulator or a documented deterministic alternative.
- [x] Configure a non-hosted deterministic evaluation path and document the substring-scoring deviation from the default semantic judge.
- [x] Fail closed when a task reward basis includes NL_ASSERTION, which requires an LLM judge.
- [x] Keep the evaluator-side Task object separate from the agent/user prompt adapters and journal evaluation boundaries.
- [ ] Verify evaluator-only fields never enter agent-visible prompts or logs in a real τ-bench end-to-end run (adapter-level boundary tests are in place).
- [x] Add a fresh-instance environment factory that applies task initialization exactly once with strict replay, records agent/user DB fingerprints, and reconstructs a new instance on restore.
- [x] Run the pinned, isolated real-airline environment smoke script and confirm two fresh instances have matching initial DB hashes (task 0, user-run 2026-12-24; zero model/tool calls).
- [ ] Validate actual τ-bench task initialization and tool idempotency in an isolated dependency install. Tool mutation metadata is now inspected by the smoke script; τ-bench does not declare idempotency, so RACE must not infer it from READ/WRITE or mutates_state metadata.
- [ ] Extend per-task call/token reservation to include all agent and user-simulator calls.
- [ ] Journal every model dispatch and tool invocation with durable before/after records.
- [x] Add mocked offline tests for deterministic evaluator configuration, unsupported judge rejection, and evaluation journaling.
- [ ] Add full offline integration tests for success, tool failure, ambiguous model outcome, interrupted task and recovery verification.
- [ ] Freeze task IDs, trial count, seeds, split policy, resource ceilings and analysis plan.
- [ ] Obtain explicit live-inference approval before any Qwen generation.

## Upstream references

- Repository and license: https://github.com/sierra-research/tau2-bench
- Release notes: https://github.com/sierra-research/tau2-bench/blob/main/RELEASE_NOTES.md
- Frozen text benchmark manifest: https://github.com/sierra-research/tau2-bench/blob/main/data/tau2/benchmarks/text.json
- Agent developer guide: https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/agent/README.md
- Task schema and evaluation: https://github.com/sierra-research/tau2-bench/blob/main/docs/evaluation.md
- Runner architecture: https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/runner/README.md
- Getting started and dependencies: https://github.com/sierra-research/tau2-bench/blob/main/docs/getting-started.md


## Tool semantics: DB mutation is not idempotency

The real pinned English-airline toolkit exposes 14 tools: six declared WRITE, six READ, and two GENERIC (`calculate` and `transfer_to_human_agents`). The 2026-12-24 local smoke inspected these declarations without executing any tool. The RACE tool-outcome classifier now records both the benchmark's DB-mutability flag and the declared tool type. A lost or error response from a GENERIC tool requires reconciliation even when `mutates_state=False`; this is deliberately conservative because generic operations are not guaranteed to be read-only or repeatable. In particular, `transfer_to_human_agents` represents a handoff, not a database read. A successful response is never repeated automatically. READ errors or lost READ responses may be considered for retry, but this is not an automatic retry instruction and still requires caller-level policy.

Neither `ToolType.WRITE` nor `mutates_state=True` proves non-idempotency, and neither `ToolType.READ` nor `mutates_state=False` proves idempotency. The benchmark metadata describes operation category/database mutation, not a complete idempotency contract. No automatic tool retry is implemented.


## State-fingerprint reconciliation evidence

The journaled orchestrator now captures τ-bench agent/user DB hashes immediately before and after each tool dispatch. This adds state-transition evidence without issuing extra benchmark tool calls or copying DB contents into the journal. Outcomes are `changed`, `unchanged`, or `unavailable`. The evidence is intentionally limited: an aggregate hash delta does not prove the requested operation's semantic postcondition, and an unchanged DB hash does not exclude non-DB effects (notably generic handoffs). Therefore every WRITE and GENERIC outcome continues to require tool-specific postcondition verification, even when the DB hash is unchanged. If hashes cannot be captured, the state result is `unavailable`; the system does not infer that state is unchanged. No retry or recovery action is triggered by fingerprint comparison.


## First semantic postcondition verifier: airline cancellation

The first tool-specific verifier is implemented for `cancel_reservation`. It consumes a reservation snapshot obtained from a read-only observation and checks three conditions: the returned reservation ID matches the requested ID (case-insensitively), the reservation status is `cancelled`, and payment-history amounts sum to zero independently for every payment ID. This reflects the pinned airline tool implementation, which marks the reservation cancelled and appends a negative payment entry for each existing payment-history entry.

The verifier returns one of `verified`, `not_verified`, or `inconclusive`; missing or malformed observation fields never count as success. It is a pure function and does not call the environment, issue a tool call, trigger a model call, or authorize a retry. A production reconciliation observer must separately journal and account for its read-only `get_reservation_details` call before this verifier is wired into ambiguous-outcome handling. Until that observer and its resource accounting are implemented, this is verifier logic only—not automatic recovery or end-to-end reconciliation.


## Journaled semantic reconciliation observer and shared tool budget

A native airline reconciliation observer now performs the read-only `get_reservation_details` observation after an ambiguous cancellation. Before dispatch it verifies that τ-bench declares the tool as `READ` and `mutates_state=False`; if either property cannot be established, the observer fails closed without issuing the call. The observation has write-ahead dispatch, received/unknown outcome, and postcondition-verification journal events. Reservation contents are not copied into the journal; only a canonical SHA-256 fingerprint and verification summary are recorded.

The observer consumes a shared `BenchmarkToolBudget`, separate from the Qwen `ResourceBudget`. The journaled orchestrator constructs it with the exact same environment, journal, and budget used for tool dispatch. Every agent-issued tool call, simulated-user tool call, and reconciliation read consumes the same task-level call ceiling; user and agent calls are separately labelled in the budget reservation. A budget-exhausted observation is blocked before dispatch and recorded as unavailable/inconclusive. A read whose outcome is unknown returns `INCONCLUSIVE`; it is not retried.

The journaled orchestrator now invokes this observer automatically when an **agent-issued** `cancel_reservation` returns an error ToolMessage or an exception escapes the environment dispatch boundary. It does not observe successful cancellation responses, user-issued cancellation calls, or ambiguous outcomes from other tools. Exactly one read-only `get_reservation_details` observation is attempted. Its `verified`, `not_verified`, or `inconclusive` result is retained in `race_reconciliation_results` and a journal event attaches the evidence to the recovery context. The adapter does not itself choose or execute a recovery action: in particular, it never retries cancellation or performs another mutation.

Offline fake-environment tests cover an error response after a successful state mutation (verified), an error response with unchanged state (not verified), successful cancellation (no extra read), unknown observation outcome (inconclusive, no second read), and user-issued tool budget accounting without invoking the agent cancellation policy. The adapter now exposes `build_recovery_plan(diagnosis, state, dispatch_id=...)`, which selects the deterministic RACE plan using the matching reconciliation result. A verified postcondition resolves the ambiguous mutation and permits CONTINUE without repeating it; NOT_VERIFIED, INCONCLUSIVE, missing/unknown status fail closed to STOP. The policy gate is covered by unit tests, including the adapter-to-policy evidence path. A new `run_tau2_simulation` lifecycle runner now constructs the journaled native orchestrator, calls its native `run()` template method (initialize → half-duplex step loop → termination checks → finalize), then passes the returned `SimulationRun` and the separate evaluator-only Task to deterministic evaluation. It requires distinct agent-visible/evaluator Task objects with matching IDs and strips `evaluation_criteria` from the Task supplied to the orchestrator. The caller must also ensure preconstructed agent/user transports were not independently seeded with evaluator labels. The runner returns the native run, reward, orchestrator, and reconciliation evidence; recovery plans remain available through `build_recovery_plan` and are not auto-executed. New offline tests verify lifecycle invocation, task separation, criteria stripping, and evaluation ordering using a stub of the native orchestrator interface. In addition, the pinned τ-bench package has now completed a real no-inference runtime lifecycle smoke. A pinned-package no-inference lifecycle smoke is available as `scripts/validate_tau2_lifecycle.py`. It verifies the τ-bench checkout is exactly `9daa383b5fe51615248e320759c86a9e100ba5fa`, runs the native half-duplex `Orchestrator.run()` with scripted (non-LLM) agent/user participants, performs exactly one native `get_reservation_details` READ call, verifies shared tool-budget accounting, and invokes the deterministic evaluator only after the `SimulationRun` is returned. It refuses to run if that tool is not declared READ/non-mutating. It uses task 0 only as a smoke fixture; its scripted user/agent messages are not a benchmark trial and its reward must not be reported as benchmark performance. The script requires the pinned source checkout and airline data to be installed/available in the active Python environment. Run from the RACE project directory with the τ-bench smoke environment activated:\n\n```bash\nexport TAU2_SOURCE_DIR="$HOME/Desktop/tau2-bench-source"\nexport TAU2_DATA_DIR="$TAU2_SOURCE_DIR/data"\npython scripts/validate_tau2_lifecycle.py\n```\n\nThe user executed this smoke successfully on 2026-12-24. It printed `TAU2_NATIVE_LIFECYCLE_SMOKE_OK`, completed native `Orchestrator.run()` and deterministic evaluation with reward 1.0 for the scripted task-0 fixture, dispatched exactly one `get_reservation_details` READ/non-mutating call, consumed one of two shared tool-budget calls, and made zero Qwen/hosted model calls and zero mutating tool calls. This reward is only a smoke-fixture result, not benchmark performance. The next gate is a controlled ambiguous-mutation test that verifies postcondition reconciliation and recovery-plan selection without automatic retry.


## Controlled ambiguous-cancellation runtime smoke

A second no-inference script, `scripts/validate_tau2_ambiguous_cancel.py`, now exercises the ambiguous-mutation path against the pinned native τ-bench airline environment. It uses a fresh in-memory task-0 environment and scripted participants. The native `cancel_reservation` tool is allowed to execute once; a test wrapper then converts its successful native result into an error ToolMessage to simulate a response lost after the database mutation. The journaled orchestrator must make exactly one read-only `get_reservation_details` observation, verify the cancelled status and balanced payment reversals, and expose the evidence to `build_recovery_plan`. The expected policy is `CONTINUE` after verified completion, never a second cancellation. The script performs no Qwen or hosted model calls and changes no external state. It is a controlled fault-injection integration smoke, not a benchmark trial. The user ran this script successfully on 2026-12-24 against the pinned native τ-bench checkout. Output marker: `TAU2_AMBIGUOUS_CANCEL_RECONCILIATION_OK`; simulation ID `77738a3f-1a88-4d52-b7d0-2d8d1f41b6a3`; task `0`; one native cancellation dispatch; one read-only reconciliation; postcondition `verified`; recovery action `continue`; shared tool budget 2/3; zero Qwen/hosted model calls; zero automatic mutation retries. This confirms the controlled ambiguous-mutation path in a native in-memory environment. It remains an integration smoke, not a benchmark trial or performance result.

Run from the RACE project directory with the isolated τ-bench smoke environment active:

```bash
export TAU2_SOURCE_DIR="$HOME/Desktop/tau2-bench-source"
export TAU2_DATA_DIR="$TAU2_SOURCE_DIR/data"
python scripts/validate_tau2_ambiguous_cancel.py
```


## Inconclusive reconciliation negative-control smoke

A third no-inference script, `scripts/validate_tau2_inconclusive_cancel.py`, exercises the fail-closed branch against the same pinned native τ-bench airline environment. It allows the native `cancel_reservation` mutation to execute once, then simulates a lost mutation response. The subsequent read-only `get_reservation_details` reconciliation is dispatched once but its response is deliberately interrupted. RACE must record an unknown observation outcome, attach `inconclusive` evidence to the recovery context, and select `STOP`. The script independently checks that the native cancellation happened, that no second cancellation was dispatched, and that the shared tool budget records one mutation plus one reconciliation reservation. It makes no Qwen or hosted model calls and is a controlled negative-control integration smoke, not a benchmark trial.

Run from the RACE project directory with the isolated τ-bench smoke environment active:

```bash
export TAU2_SOURCE_DIR="$HOME/Desktop/tau2-bench-source"
export TAU2_DATA_DIR="$TAU2_SOURCE_DIR/data"
python scripts/validate_tau2_inconclusive_cancel.py
```

Expected success marker: `TAU2_INCONCLUSIVE_CANCEL_FAIL_CLOSED_OK`. The test is committed as a runnable check; it is not yet recorded as user-executed runtime evidence until its output is returned.
