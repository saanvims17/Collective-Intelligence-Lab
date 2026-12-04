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
3. Before generation, the adapter reserves the configured maximum input allowance and `max_output_tokens` against the shared experiment spend ceiling; the condition pool reserves the API-reported input count and maximum output allowance.
4. The generation response's provider-reported input and output usage reconciles both reservations. The preflight count is not substituted for actual usage.
5. An unknown model, missing usage record, changed served model, or ambiguous transport failure fails closed. Ambiguous requests retain their reservation instead of assuming they were free.
6. A single `BudgetGuard` instance must be shared by initial C1, the original A executor, the B/C/D executors, and the D aggregator. `run_and_persist()` validates that the original executor, aggregator, and every fresh branch executor share the same guard before condition A makes an API call. The runner labels fresh executors with their condition names for accounting.

The default per-request input allowance is 20,000 API-counted input tokens and the default output allowance remains the adapter's configured `max_output_tokens` (currently 350 unless overridden). At these limits, one GPT-6 Luna request reserves up to approximately ₹0.2675 using the configured rates and FX.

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
- Each generation request now incurs an additional preflight input-token-count API request. It is not a model generation call; record its request/latency overhead separately if reporting end-to-end runtime. Do not assume it is free without checking the applicable API terms and billing information.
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

The preflight count request is an additional network request, separate from
generation. It does not create a model answer. The SDK requirement is
`openai>=2.54.0,<3`. No live count request was made while implementing or
testing this integration; adapter tests use mocked count responses.
