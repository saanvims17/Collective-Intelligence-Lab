# Local Ollama Feasibility Track

**Status:** Engineering feasibility implementation only. No benchmark execution is authorized by this document.

## Separation from the OpenAI pilot

The frozen `configs/technical_pilot_v1.json` remains the OpenAI technical-pilot configuration. This local track uses `configs/ollama_local_feasibility_v1.json` and must be treated as a separate runtime feasibility setup. Do not edit the frozen OpenAI config or interpret its approval status as approval for local generation.

## Adapter layout

- `src/agent/ollama_executor.py`: local C1 executor using Ollama `POST /api/chat`.
- `src/agent/ollama_aggregator.py`: independent local condition-D aggregator.
- `tests/test_ollama_executor.py`: mocked transport tests; no local inference.
- `tests/test_ollama_aggregator.py`: mocked transport tests; no local inference.

The adapters reuse provider-agnostic schemas and runner result types. They do not import or modify the OpenAI executor or aggregator. No paid-API `BudgetGuard` is used.

## State continuity and isolation

- A reuses the original executor object. Its Ollama conversation messages remain in that object's memory.
- B, C, and each D agent must be created as fresh executor instances.
- C receives the checkpoint observable state, not A's retained message history.
- D1, D2, and D3 each receive the same checkpoint state in separate fresh instances. They do not share message histories.
- The aggregator is called only after all three D agent states are available.
- Only structured observable outputs are appended to the retained conversation. Hidden chain-of-thought is neither requested nor persisted.

This is not equivalent to OpenAI Responses API server-side `previous_response_id` chaining: local Ollama continuation resends the retained message list on each call. This difference must be reported in any comparison.

## Runtime and concurrency

The feasibility configuration records a 4096-token context window, 350 maximum generated tokens per call, two Ollama parallel slots, one loaded model, and a queue limit of eight. The observed scheduler processes two requests concurrently and queues the third D request. Three independent D client requests therefore do not mean three-way simultaneous generation.

The adapter sends `num_ctx` explicitly. A model tag alone does not pin an immutable model build; record the actual local model digest and Ollama version before an approved run.

## Input reservation and usage accounting

Before a request, the adapter computes a conservative UTF-8 byte-count allowance over serialized messages and the JSON schema, plus fixed overhead. This is not an exact tokenizer count. The existing `ConditionTokenBudget` interface names this field in tokens, while post-generation reconciliation uses Ollama's reported `prompt_eval_count` and `eval_count`. Those quantities are not guaranteed to share the same unit.

Consequently, this mechanism is an application-level protective guard, not a validated matched-token budget. The configuration and persisted metrics must preserve that caveat. A future calibrated implementation should use the exact local model tokenizer or a verified Ollama token-counting endpoint and test equivalence before making token-efficiency claims.

If a request times out or otherwise has an ambiguous outcome, its reservation is retained and the condition is halted rather than assuming that no generation occurred. Automatic retries are disabled.

## Validation status and next gates

The new tests are mock-only and have not yet been run in the user's local environment. No local Ollama adapter call, benchmark task, sampler, or experiment runner execution is authorized by adding these files.

Before any local generation:
1. Pull this branch and run the mock-only test suite.
2. Resolve all test failures and inspect the resulting diff.
3. Confirm the local Ollama server version, exact model digest, and configured context behavior.
4. Decide whether byte-based reservation is acceptable for a feasibility smoke test or whether exact tokenizer accounting is required.
5. Approve a separate, narrowly scoped local smoke test explicitly.

A local feasibility smoke test does not establish answer quality, causal benefit, sustained-load stability, or confirmatory evidence.
