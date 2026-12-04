# Input-Token Measurement: Offline Checks and API Preflight

## Offline byte-accounting checks

The function `conservative_input_token_estimate` remains available for offline
implementation tests. It serializes payloads and optional schemas as compact
UTF-8 JSON and adds a fixed 512-byte allowance.

The tests in `tests/test_token_estimator_validation.py` verify deterministic
byte accounting, schema inclusion, multilingual UTF-8 handling, and scaling
with payload size. They do **not** establish tokenizer accuracy or a safe upper
bound on provider tokens. This helper is not used by live C1 or D budget
enforcement after the exact-count integration.

## Live-path input-token preflight implementation

The C1 executor and D aggregator now call
`client.responses.input_tokens.count(...)` before each budget-controlled
generation request. The preflight request carries:

- the same model ID;
- the same input messages;
- the Pydantic JSON schema used for structured output, supplied as a strict
  JSON-schema text format;
- `previous_response_id` for a chained C1 request, so the server-side prior
  response context is included in the count.

The API-reported `input_tokens` value is used for the per-call input-cap check
and condition-level input-token reservation. Missing counter support or an
invalid count fails closed. Generation-response usage is still authoritative
when reconciling actual usage and spend.

The official API reference documents `POST /v1/responses/input_tokens` as
returning the input-token count for the supplied request. See the OpenAI
[Python API reference](https://developers.openai.com/api/reference/python/resources/responses/subresources/input_tokens/methods/count)
and [HTTP API reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count).

## Important distinction

The preflight count is an additional API network request, not a model
generation call. It adds request overhead and should be included in end-to-end
latency accounting if latency is reported. Do not assume it is free without
checking applicable billing terms. The matched C/D generation-call allocation
is unchanged, but preflight requests occur once per generation request.

The global spend guard still reserves the configured maximum input/output
allowance before generation and reconciles the generation response's actual
usage. The input-token-count result does not replace provider-reported
generation usage.

## Validation status

- Offline byte-accounting tests: previously passed 6/6 in the user's local run.
- Exact-count adapter integration: added with mocked count responses; not yet
  run by the user.
- Large-payload boundary tests: synthetic 40-passage inputs are sent through the mocked preflight adapter, which returns a simulated 20,001-token count; both C1 and the D aggregator must block generation before a model request. These tests verify fail-closed cap enforcement, **not** real tokenization accuracy or whether 20,000 tokens is sufficient for the target benchmark.
- Live API validation: not performed and not authorized by this change.

## Structured-output and output-cap validation

The C1 executor now rejects a completed state with an empty answer, a blank
completed-step description, or evidence IDs absent from the original task.
The D aggregator rejects a blank synthesis description, unknown evidence IDs,
and a complete result without an answer. Both adapters reject an API response
whose status is not `completed`, even if a mock or malformed provider payload
also exposes a parsed-looking object; C1 does not advance its response chain
after such a response.

Mock tests also simulate provider-reported output usage above the 350-token
condition allowance. The condition is halted and the overrun is recorded.
These tests verify fail-closed handling; they do **not** demonstrate that 350
tokens are sufficient for realistic benchmark outputs, nor that a provider
will always return all requested fields within that cap. Output-cap adequacy
must be checked in a separately authorized, budget-capped technical pilot by
reviewing completion status, structured-field completeness, truncation/refusal
rates, and observed output-token distributions. No live API validation is
authorized or claimed here.

## Run tests locally

```bash
PYTHONPATH=src python -m pytest tests/test_token_estimator_validation.py tests/test_openai_executor.py tests/test_openai_aggregator.py -v
```

These tests use mock clients and do not make network requests.
