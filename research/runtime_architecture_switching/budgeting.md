# API Budget Guard

**Status:** Implemented as an application-level reservation guard; integration tests use mock clients only. No live API calls are made by the test suite.

## Budget policy

| Item | Limit |
|---|---:|
| Total project budget | ₹1,500 |
| Protected contingency | ₹300 |
| Experiment spending ceiling | ₹1,200 |
| Budget conversion | ₹100 per USD |
| Configured model | `gpt-6-luna` |
| Standard uncached input price | $0.10 / 1M tokens |
| Conservative input rate configured | $0.125 / 1M tokens (cache-write rate) |
| Standard output price | $0.50 / 1M tokens |

The USD/INR conversion is intentionally rounded up for planning. Refresh it before a real run. The guard uses the published cache-write input rate ($0.125) rather than the lower uncached input rate ($0.10), avoiding an underestimate if cache writes are billed. Pricing and conversion metadata are stored in `configs/budget.json`.

Pricing source: https://developers.openai.com/api/docs/models/gpt-6-luna

## How the guard works

1. Before each generation request, each adapter calls the Responses input-token-count endpoint with the same model, input, previous-response context (when present), and strict structured-output JSON schema.
2. The adapter blocks locally if the API-reported input-token count exceeds its configured per-call input allowance.
3. Before generation, the adapter reserves the API-reported input-token count and `max_output_tokens` against the shared experiment spend ceiling; the condition pool reserves the same input count and maximum output allowance.
4. The generation response's provider-reported input and output usage reconciles both reservations. The preflight count is an admission-control value, not a substitute for actual usage.
5. An unknown model, missing usage record, changed served model, or ambiguous transport failure fails closed. Ambiguous requests retain their reservation instead of assuming they were free.
6. A single `BudgetGuard` instance must be shared by initial C1, the original A executor, the B/C/D executors, and the D aggregator. `run_and_persist()` validates that the original executor, aggregator, and every fresh branch executor share the same guard before condition A makes an API call. The runner labels fresh executors with their condition names for accounting.

The pilot v2 per-request input allowance is 20,000 API-counted input tokens and its output allowance is 2,000 tokens. The pilot pins GPT-6 Luna `reasoning.effort` to `medium`; reasoning tokens are included in Responses `output_tokens` and consume this output allowance. At these limits, one request reserves up to ₹0.35 using the conservative configured input rate and FX. The default adapter constructor remains 350 output tokens for existing unit tests and non-pilot uses; the pilot launcher always passes the versioned 2,000-token setting.

## Matched C-versus-D token allowances

The primary comparison uses a separate `ConditionTokenBudget` for C and D. Both pools have identical input and output ceilings. D1, D2, D3, and the aggregator share the D pool; C's one executor uses the C pool. Each request first obtains an API-reported input-token count, reserves that count and maximum output, then reconciles both dimensions against provider-reported generation usage. The reservation operation is thread-safe, so concurrent D calls cannot collectively reserve beyond the D ceiling. An ambiguous request retains its reservation and halts that condition; a provider-reported overrun is recorded and also halts the condition.

For s configured post-checkpoint steps per D agent, the runner allocates `3 × s + 1` total calls to both architectures:
- D: three agents × s calls, plus one aggregator call.
- C: one continuing executor × (3 × s + 1) sequential calls.

The initial C1 request that creates the checkpoint is pre-treatment and excluded from the C/D condition pools, but remains charged to the shared experiment-wide `BudgetGuard`. A/B diagnostic calls are also outside the matched C/D pools and remain subject to that global spend ceiling.

The aggregate ceilings are derived from the common per-call limits:
- input ceiling = `max_input_tokens_per_call × (3 × s + 1)`;
- output ceiling = `max_output_tokens × (3 × s + 1)`.

This gives C the same number of call opportunities and the same aggregate input/output ceilings as D, while D distributes its calls across independent parallel agents and a final aggregator. Repeated checkpoint inputs and aggregator inputs are not free. The runner records both condition-budget snapshots in the experiment ledger.

The design matches API-call opportunities and token ceilings; it does not make sequential and parallel execution identical in latency or internal compute. Actual usage, cost, and wall-clock latency must still be reported. The API-counted input allowance is not a provider-enforced billing ceiling.

## Usage pattern

Load the same guard once and pass it to every API-backed component:

```python
from budget import BudgetGuard, load_budget_policy
from agent import C1Agent, FourConditionRunner
from agent import OpenAIC1StepExecutor, OpenAICentralAggregator
from persistence import ExperimentLedger

policy = load_budget_policy("configs/budget.json")
budget_guard = BudgetGuard(policy)

# Initial C1 must use this same guard.
initial_executor = OpenAIC1StepExecutor(
    model="gpt-6-luna",
    budget_guard=budget_guard,
    budget_stage="initial_c1",
)

# After checkpoint capture, create all fresh branch executors with it.
runner = FourConditionRunner(
    executor_factory=lambda: OpenAIC1StepExecutor(
        model="gpt-6-luna",
        budget_guard=budget_guard,
    ),
    aggregator=OpenAICentralAggregator(
        model="gpt-6-luna",
        budget_guard=budget_guard,
    ),
)

ledger = ExperimentLedger("data/experiments.sqlite3")
# Pass initial_executor as original_executor to run_and_persist.
# Inspect budget_guard.snapshot() after each run.
```

Do not construct a new guard for each branch. That would reset the spend counter and defeat the experiment-wide ceiling.

Live OpenAI SDK clients cannot be created by either adapter without a `BudgetGuard`. Tests may inject mock clients without one; real requests must use the configured guard. The synthetic smoke-test script also loads `configs/budget.json` and reports the resulting budget snapshot.

## Important limitations

- This is a local application-level safeguard, not a provider-enforced billing ceiling.
- The Responses input-token-count endpoint is called before generation and includes the supplied structured-output schema and `previous_response_id` context. The generation response's own usage remains authoritative for reconciliation. If actual generation usage exceeds its reservation, the guard records the overrun and blocks subsequent calls, but cannot reverse the already completed call.
- Each budget-controlled generation request is preceded by an additional input-token-count API request. OpenAI currently documents this endpoint as free and says it does not consume normal model inference quota. It is still a separate network operation, so record its attempt and latency separately when reporting end-to-end runtime.
- The per-call allowance and output cap must be conservative enough for the full prompt, including response-chain context and structured-output schema.
- Use the OpenAI project's own usage/spend controls as an additional outer safeguard. Do not treat this local guard as a substitute.
- The guard uses a conservative input rate equal to the published cache-write rate and standard output pricing. It does not model tool-call fees, regional/Fast processing uplifts, or other modalities. Those features must remain disabled or be added to the pricing policy before use.
- No benchmark or confirmatory run is authorized by this implementation. Freeze prompts, model, dataset, token controls, and evaluation first.


## Exact input-token preflight

Budget-controlled C1 and D aggregation requests use
`client.responses.input_tokens.count(...)` before generation. The request
includes the exact input messages, model, structured-output JSON schema, and
`previous_response_id` for chained C1 execution. A missing counter or invalid
count fails closed; the byte-based helper remains only for offline byte-accounting
tests and is not used to enforce live input-token ceilings.

The preflight count request is a separate network operation and does not create
a model answer. OpenAI documents the Responses input-token counting endpoint as
free and states that it does not consume normal model inference quota; the later
generation request is billed separately. The endpoint's latency is still part of
end-to-end runtime, but its token count must not be added to generation usage or
model spend. See
https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens.
The SDK requirement is `openai>=2.54.0,<3`. No live count request was made
while implementing or testing this integration; adapter tests use mocked count
responses.


## Request-level accounting and audit records

Each preflight and generation attempt is recorded separately. Preflight attempts
include the exact counted input-token value but do not create spend receipts because
the counting endpoint is free. A generation exception is recorded as
`unknown`, not simply `failed`, because a timeout or client-side parsing error
does not prove that the provider did not process the request. Its reservation is
retained and linked to the attempt by `reservation_id`.

For every generation response with valid provider usage, the shared guard stores
a per-call receipt containing the stage, requested and served model, input and
output tokens, reservation ID, and estimated USD/INR cost using the configured
conservative rates. This is an experiment-side estimate, not an invoice amount.
Audit snapshots also
preserve the pricing policy, USD/INR conversion, and unresolved reservation
details. Completed and failed checkpoint-backed runs persist this audit in the
experiment ledger; initial C1 failures persist it alongside the independent
failure record when the executor has a shared budget guard.

## Project-wide OpenAI spend monitor

The separate read-only monitor queries the official organization Costs API and filters
by `OPENAI_RESEARCH_PROJECT_ID`. It makes **no model-generation requests** and does
not use the experiment runner's local ledger, so it can include other API usage
attributed to the same dedicated OpenAI project.

### One-time setup

1. Create a dedicated OpenAI Platform project for this research and use its exact
   `proj_...` Project ID.
2. Create an organization Admin API key with access to the Costs API. Keep it only
   in the local `.env`; never paste it into chat, source files, or Git.
3. Copy `.env.example` to `.env` (or add the variables to the existing local file).
4. Set `OPENAI_COSTS_START_DATE` to the UTC calendar date the dedicated project was
   created. This establishes the start of the cumulative project-cost window.
5. Keep `.env` private. The project `.gitignore` excludes it.

### Run manually

From the research project directory:

```bash
python scripts/check_project_spend.py
```

The script fetches all daily pages from the configured start date, sums USD costs
attributed to the selected project, and displays cumulative reported spend. On macOS
it sends a desktop notification when a threshold is first crossed:
- $5: early warning
- $10: high-spend warning
- $12: experiment-spend ceiling; stop new experiments and review the budget

Notification state is stored outside the repository in
`~/.runtime_architecture_switching_cost_monitor.json`. To print alerts without
desktop notifications, run with `--no-notify`.

### Important interpretation

- The Costs API supports daily buckets only; recent usage may not appear immediately.
- This monitor is a read-only reporting and notification tool, not a provider-enforced
  hard spending cap. Configure OpenAI project/org spend limits separately.
- The project must be dedicated to this research. The monitor counts all costs
  attributed to that project, not just requests launched by this repository.
- The $12 alert is a stop-and-review signal, not an automatic way to cancel requests.
- A successful monitor run confirms only that the Costs API could be queried. It does
  not authorize or perform any model generation, benchmark run, or pilot.


## Reasoning-token accounting

When the Responses usage object exposes
`output_tokens_details.reasoning_tokens`, the executor and aggregator record
that value in each request's `RequestMetrics`. The total `output_tokens` remains
the billing and token-pool quantity and already includes reasoning tokens; do
not add reasoning tokens to output usage a second time. Missing reasoning-token
detail is recorded as `null`, not inferred.
