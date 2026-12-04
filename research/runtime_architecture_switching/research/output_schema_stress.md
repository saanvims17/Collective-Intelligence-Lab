# Structured-Output Stress Validation

## Purpose

Check that the observable C1 step and condition-D aggregation contracts preserve
all required fields and do not silently discard long or multilingual content.
All tests are offline and use synthetic values.

## Coverage

The mock-only suite in `tests/test_output_schema_stress.py` checks both
`C1StepOutput` and `AggregationOutput` for:

1. exact required-field presence in the generated JSON schema;
2. rejection of missing required fields;
3. rejection of undeclared fields;
4. JSON round-trip preservation with many evidence IDs, uncertainties,
   remaining tasks, assumptions, and Unicode text;
5. preservation of long field values without silent truncation.

The suite records UTF-8 serialized byte size for a synthetic high-cardinality
payload. Bytes are not model tokens and must not be presented as a token
estimate.

## What this establishes

Passing these tests establishes that the local Pydantic contracts can represent
and round-trip the tested synthetic payloads. It also checks that strict
structured-output schemas declare all seven fields as required and disallow
additional properties.

## What this does not establish

These offline tests do not establish:

- whether a model can reliably generate every field within 350 output tokens;
- whether the 20,000-token input allowance is suitable for actual benchmark items;
- whether the Responses API returns a complete structured result for realistic
  MuSiQue tasks;
- answer or supporting-fact accuracy;
- latency, cost, or live API behavior.

The 350-token output setting remains a provisional ceiling, not a validated
sufficiency threshold.

## Required technical-pilot observations

After the actual MuSiQue development records have been inspected and a pilot
has been explicitly authorized, record for each generation:

- configured output-token ceiling and provider-reported output tokens;
- response status and incomplete reason, if supplied;
- whether all seven structured fields are present and valid;
- whether the answer is empty when status is complete;
- whether evidence IDs are valid against the task's supplied passages;
- refusal, parse, validation, and truncation failures;
- actual task/prompt shape and relevant request metadata.

Do not increase the cap based only on synthetic byte size. Any cap change must be
applied consistently to C1, D1-D3, and the D aggregator and reflected in the
matched condition token pools and frozen configuration.

## Benchmark-data dependency

The benchmark plan currently names MuSiQue-Ans as a candidate, but the actual
development JSONL records have not yet been inspected in this research track.
Do not assume field names, passage counts, sentence annotations, or record
shape from the dataset name alone. Inspect a licensed local copy and document
the exact observed schema before implementing dataset adapters or selecting
items.
