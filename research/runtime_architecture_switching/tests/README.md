# Tests

The standard suite is offline and uses mocked model responses. No test should
make a live model-generation or input-token-count API request.

Implemented coverage includes:
- benchmark record parsing and agent/evaluator separation;
- checkpoint serialization, hashing, and fixed-step capture;
- equality of permitted checkpoint information across experimental arms;
- four-condition execution and matched C/D token pools;
- request-level spend reservations, preflight/generation attempts, and failure persistence;
- exact structured-output input-token counting, including prior-response context and pinned reasoning effort;
- reasoning-token extraction when provider usage exposes it;
- output normalization and official MuSiQue evaluator compatibility;
- technical-pilot config, dataset, manifest, prompt-hash, and resource-arithmetic validation.

Run the suite from this directory with `pytest -v`. Live execution is not part
of pytest and requires the separate pilot approval gates.
