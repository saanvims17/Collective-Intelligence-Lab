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

## Pinned Qwen 3.5 renderer/tokenizer equivalence

A source-level review of Ollama **v0.40.25** resolves the earlier segment
tokenization concern for the pinned Qwen 3.5 renderer:

- The renderer registry maps `qwen3.5` to `Qwen35Renderer`.
- `Qwen35Renderer` implements the ordinary `Renderer.Render` method and
  returns one flat string. It does not implement `SegmentRenderer`.
- `RenderSegmentsWithRenderer` returns `nil` for renderers that do not
  implement `SegmentRenderer`.
- Consequently, `server.renderPromptSegments` returns no segments for this
  renderer. `chatPrompt` uses the flat rendered prompt, and
  `promptTokenizer(r)` falls back to `r.Tokenize(ctx, prompt)` when segments
  are nil.
- The client sends that same rendered string as `text/plain` to the runner's
  `/v1/tokenize` endpoint. This matches the flat-tokenization branch used by
  the pinned Qwen 3.5 chat path.

This resolves the specific segment-loss concern **for the pinned Qwen 3.5
renderer only**. It does not establish equivalence for other renderers, models,
or future Ollama versions. The runtime must remain pinned to the audited
Ollama version and Qwen 3.5 renderer/model identity. If either changes, this
source-level equivalence review must be repeated before enabling preflight.

The debug-render request itself is valid on `/api/chat`: Ollama v0.40.25
defines `_debug_render_only` on `ChatRequest`; `ChatHandler` returns the
rendered prompt before calling the runner's chat/generation method.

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

1. Run the focused tokenizer-preflight and budget tests.
2. Run the complete runtime-architecture-switching test suite.
3. Verify the runner discovery pattern on the actual Mac installation and
   record the discovered PID, port, and executable identity.
4. Add request-level runner identity continuity checks so the runner used for
   tokenization is demonstrably the runner that will serve the following
   generation request; fail closed if the identity changes.
5. Perform a separately authorized **no-generation** diagnostic against the
   pinned local runner, comparing the preflight count with known tokenizer
   audit cases. Do not use the methodological pilot for this verification.
6. Keep the opt-in flag disabled until Protocol 1.1 approval.
