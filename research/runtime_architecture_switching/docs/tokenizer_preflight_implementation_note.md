# Protocol 1.1 Tokenizer Preflight — Implementation Note

**Status:** Implemented behind an opt-in flag; not yet locally test-verified; not enabled for the methodological pilot.

## Request-counting path

The opt-in implementation uses two no-generation steps immediately before
`/api/chat` generation:

1. POST the same model, messages, think setting, structured-output format, and
   relevant options to Ollama `/api/chat` with
   `_debug_render_only: true`.
2. Read `_debug_info.rendered_template` from the response and send that exact
   rendered prompt to the active runner's `/v1/tokenize` endpoint.

This avoids maintaining a second Python implementation of the Qwen renderer.
The debug-render branch returns before the server's completion/generation
request. The server applies structured-output constraints separately in its
completion request; the schema is passed unchanged to the debug-render request
but is not manually appended to the rendered prompt.

The implementation discovers the active runner port after debug rendering and
requires exactly one runner process matching the configured model. Missing
debug output, runner ambiguity, tokenizer errors, invalid token IDs, and
counts above the configured per-call ceiling all fail closed.

## Reconciliation

- The preflight token count is recorded on the successful/failed preflight
  `RequestAttempt`.
- The subsequent Ollama `prompt_eval_count` must exactly equal the preflight
  count.
- A mismatch blocks successful completion. If a C/D condition reservation
  exists, actual usage is reconciled and the condition is halted.
- The existing byte ceiling remains an independent guard.
- The existing output-token and aggregate condition-budget guards remain in
  place.

## Compatibility and activation

`OllamaConfig.require_tokenizer_preflight` defaults to `false`. This is
intentional: Protocol 1.0's frozen runtime behavior is unchanged. Protocol 1.1
must explicitly opt in only after the amendment is approved and its config,
manifest, tests, and authorization are versioned together.

No active methodological pilot config or authorization artifact was changed.
No live inference was performed while adding this implementation.

## Upstream Ollama 0.40.25 source references

- [Qwen 3.5 renderer](https://github.com/ollama/ollama/blob/v0.40.25/model/renderers/qwen35.go)
- [Chat prompt rendering and tokenization](https://github.com/ollama/ollama/blob/v0.40.25/server/prompt.go)
- [Chat debug-render return and completion dispatch](https://github.com/ollama/ollama/blob/v0.40.25/server/routes.go)
- [Chat response debug information](https://github.com/ollama/ollama/blob/v0.40.25/api/types.go)

## Remaining verification

1. Run the new focused tokenizer-preflight and budget tests.
2. Run the complete runtime-architecture-switching test suite.
3. Confirm the Mac runner process command still matches the discovery pattern.
4. Perform a separately authorized no-generation diagnostic against the
   pinned local runner, comparing preflight counts with known tokenizer audit
   cases.
5. Keep the opt-in flag disabled until Protocol 1.1 approval.
