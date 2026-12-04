# C1 — Single-Agent Baseline Specification

**Status:** Provisional. This is the Phase 3.1 design record, not a locked implementation specification.

## Definition

C1 is one generalist LLM reasoning executor that operates sequentially over a task. It may make multiple model calls, but it does not delegate reasoning to independent agents or aggregate their outputs.

One agent does not mean one LLM call. The unit is the active reasoning executor.

## Proposed architecture

1. Receive task objective, constraints, and evidence.
2. Generate a response or next action.
3. Update observable execution state.
4. Check completion and resource limits.
5. If incomplete, continue with the same executor.
6. At the predefined checkpoint, freeze the observable state.
7. Continue to final completion in condition A, or use the checkpoint for conditions B/C.

## Components to specify

| Component | Current proposal | Status |
|---|---|---|
| Model | One fixed, pinned LLM model/version | Unresolved |
| Decoding | Fixed temperature and other sampling parameters | Unresolved |
| System instructions | One frozen generalist prompt | To be drafted |
| Context | Task, evidence, and permitted execution history | Provisional |
| Memory | Isolated, execution-scoped memory | Provisional |
| Tools | Initially disabled unless benchmark requires them | Provisional |
| Loop | Sequential model calls by the same executor | Provisional |
| Stopping | Completion signal or fixed iteration/resource limit | Unresolved |
| Logging | Requests, responses, state updates, usage, latency, stop reason | Required |
| Checkpoint | Predefined trigger independent of observed outcome | Unresolved |

## Initial tool policy

Start with no external tools if the chosen benchmark can be completed from supplied evidence. This reduces confounding from tool availability, retrieval, and tool failures. If retrieval is necessary, define a common retrieval interface and identical access across conditions as a separate design decision.

## Observable state capsule

The checkpoint should preserve a structured representation containing:
- task ID and objective;
- task constraints;
- current progress;
- current partial output;
- evidence available to the executor and provenance;
- explicitly stated assumptions;
- unresolved questions;
- remaining requirements;
- execution status;
- relevant observable interaction/action history;
- model/configuration and resource metadata.

A full observable execution record should also be retained for audit and replay.

## What must not be assumed

- Do not assume hidden chain-of-thought is accessible or transferable.
- Do not assume a fresh executor can reproduce the original executor's hidden state.
- Do not give B or C additional information not available to A.
- Do not use a different model for C2 agents without explicitly treating model heterogeneity as an experimental factor.
- Do not finalize the checkpoint until its timing and eligibility are justified by the benchmark.

## Open decisions for Phase 3.1

1. Select the model based on reproducibility, access, structured output, context capacity, cost, and pilot performance.
2. Freeze the generalist prompt.
3. Define exact context serialization and memory boundaries.
4. Define whether any tools are required.
5. Define the iteration and token budgets.
6. Define the checkpoint trigger.
7. Define what state A retains and what state B/C receive.
8. Validate that the checkpoint can be replayed and audited.

## Implementation status — API-independent scaffold

The first C1 implementation is available in `src/agent/c1.py`.

- `C1Agent.capture_checkpoint(...)` builds a validated checkpoint from explicitly supplied observable task and execution state.
- `C1Agent.persist_checkpoint(...)` uses the shared checkpoint manager.
- `C1Agent.capture_and_save(...)` performs both operations.
- This scaffold makes no model/API calls and requires no API credentials.
- It does not yet implement the sequential LLM execution loop, prompt, stopping policy, checkpoint trigger, or resource accounting. Those remain to be specified and implemented before experimental runs.

The caller must supply a prespecified checkpoint identifier and state. Do not choose checkpoint timing based on whether the provisional answer appears correct.


## Fixed-step execution scaffold

The provider-agnostic sequential loop is implemented in `src/agent/c1.py`.

- `StepExecutor` defines the one-step interface. A production adapter will call the selected LLM; tests can inject a deterministic mock.
- `StepExecution` returns the next observable `ExecutionState` and that step's input/output token counts.
- `C1Agent.run_to_checkpoint(..., checkpoint_after_steps=N)` calls the same executor serially exactly N times, passing each step the previous observable state.
- The loop does not stop early when an intermediate state says `COMPLETE`. This keeps checkpoint timing independent of provisional completion or correctness.
- Token usage is accumulated across the initial C1 steps and stored in checkpoint metadata.
- The current implementation does not make API calls. The OpenAI adapter, prompt, model pin, decoding settings, retry policy, per-step output limits, and total resource ceiling are still to be added and frozen.

The fixed step count is currently a configurable engineering parameter, not yet a finalized research protocol. It must be selected during pilot design and then held constant for all benchmark tasks in a confirmatory run.


## OpenAI adapter scaffold

The provider adapter is implemented in `src/agent/openai_executor.py`, using the OpenAI Responses API and Pydantic Structured Outputs.

- `OPENAI_MODEL` or the constructor's `model` argument selects the API model ID. No model ID is hardcoded.
- The adapter submits the task and previous observable state at each sequential step.
- The response is constrained to `C1StepOutput`, then mapped into the shared `ExecutionState`.
- Input and output token counts are read from the API response usage object and returned to the C1 runner.
- SDK automatic retries are disabled (`max_retries=0`) to avoid hidden extra requests in controlled runs.
- The per-call output cap is configurable through `max_output_tokens`.
- Tests use a mocked client and do not contact the API.

This is an integration scaffold, not a frozen experimental configuration. The model ID/version, reasoning settings if any, prompts, per-step output cap, number of steps, and total input/output budget must be selected and recorded before pilot or confirmatory runs. Structured Outputs enforces schema adherence for supported models, but refusals, incomplete responses, and semantic errors still require handling and evaluation.


## OpenAI adapter and stateful continuation

The provider adapter is implemented in `src/agent/openai_executor.py`, using the OpenAI Responses API and Pydantic Structured Outputs.

- `OPENAI_MODEL` or the constructor's `model` argument selects the API model ID. No model ID is hardcoded.
- The first request supplies the task and stable developer instructions.
- The adapter retains the returned response ID in memory and passes it as `previous_response_id` on subsequent steps. Reusing the same executor instance therefore continues the same API-side C1 response chain.
- A newly constructed executor has no previous response ID. It starts a fresh execution and can receive only the task/checkpoint state supplied to it.
- The response-chain ID is deliberately excluded from the checkpoint. This preserves the distinction between A's continued execution context and C/D's checkpoint-only handoff.
- The response is constrained to `C1StepOutput`, then mapped into the shared `ExecutionState`.
- Input and output token counts are read from each API response and accumulated by the C1 runner. Chained requests bill prior input tokens again, so summing per-response usage captures the repeated input billing.
- SDK automatic retries are disabled (`max_retries=0`). The per-response output cap is configurable and must be at least 16 tokens.
- Responses are stored to support `previous_response_id` continuation. Confirm API data-retention requirements before using non-public benchmark data.
- Tests use a mocked client and do not contact the API.

This is an integration scaffold, not a frozen experimental configuration. The model ID/version, prompt version, per-response output cap, number of steps, total token/cost budget, and response-storage policy must be selected and recorded before pilot or confirmatory runs. Structured Outputs enforces schema adherence for supported models, but refusals, incomplete responses, and semantic errors still require handling and evaluation.
