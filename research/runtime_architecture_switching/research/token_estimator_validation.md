# Offline Validation of the Input Allowance Estimator

## Purpose

Validate the implementation of `conservative_input_token_estimate` without making API calls or spending budget. The current implementation serializes the request payload and optional structured-output schema as compact UTF-8 JSON, then adds a fixed 512-byte allowance.

## What this offline validation can establish

The tests in `tests/test_token_estimator_validation.py` cover representative request shapes:

- A task plus evidence and a captured checkpoint.
- Three independent agent outputs in an aggregator request.
- A structured-output JSON schema.
- Multilingual text and emoji, which exercise UTF-8 byte counting.
- Larger evidence payloads and deterministic serialization.
- Configurable fixed overhead and invalid negative overhead.

These are implementation and accounting checks. They establish that the code counts the documented serialized bytes consistently and includes the schema bytes when supplied.

## What it cannot establish

**A byte count is not a tokenizer measurement.** These offline tests do not establish that the returned number equals, or is always greater than, the target model's input-token count. They also cannot measure provider-added message framing, tool or modality overhead, hidden serialization, or the exact treatment of structured-output schemas.

Do not describe the current result as a verified token count or a proven conservative upper bound on provider tokens. It is a byte-based request-size allowance used for preflight reservation. The existing code and variable names are retained for compatibility, but this limitation must accompany any interpretation of the value.

## Future calibration against provider usage

Only after the user explicitly authorizes a technical pilot:

1. Freeze a small calibration corpus containing the same request classes used in the offline tests: task/evidence, checkpoint, agent output, and aggregator request with schema.
2. For each request, record the local byte allowance immediately before sending.
3. Record the provider-reported input-token usage from the completed response. Do not infer usage from response text or output-token counts.
4. Preserve the exact serialized request, schema version, model identifier, served model, and provider usage metadata needed to reproduce the comparison. Avoid storing secrets.
5. Calculate, by request class, the ratio `provider_input_tokens / local_byte_allowance`, the signed difference, and the frequency/magnitude of underestimation. Report the sample size and range; do not present a small pilot as a universal guarantee.
6. If the allowance underestimates provider usage, introduce a documented safety factor or model/request-class calibration rule, then rerun offline tests. Keep provider usage reconciliation and fail-closed overrun handling regardless.
7. Recheck after model, prompt, schema, serialization, or provider API changes.

Provider-reported usage is the ground truth for completed calls. Calibration itself requires API calls and is not part of this offline test step.

## Run locally

From the project directory:

```bash
PYTHONPATH=src python -m pytest tests/test_token_estimator_validation.py -v
```

This test file makes no network requests and does not instantiate an API client.
