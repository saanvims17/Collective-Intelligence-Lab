# Qwen Technical Pilot: Request-Preflight Provenance Audit (2026-12-24)

## Scope

This note records a retrospective, read-only audit of the two failed Task 1 local-Qwen pilot attempts from 2026-12-23. It does not authorize another inference run, amend Protocol 1.2, or change either run's historical classification.

No benchmark records, raw prompts, or personal data are reproduced here.

## Findings

Both runs attempted a serialized request measured at 15,852 bytes. The hard request ceiling was 16,384 bytes in both runs.

| Run | Failure time (UTC) | Recorded calibrated preflight threshold | Request result |
|---|---:|---:|---|
| Run 2 (earlier) | 17:49:16 | Not present in persisted run config | Preflight passed; generation dispatched |
| Run 1 (later) | 19:06:49 | 15,000 bytes | Rejected before generation |

The missing Run 2 field is not evidence that a 15,000-byte threshold was enforced. At that time the implementation had only the 16,384-byte hard request ceiling, so a 15,852-byte request was eligible to pass preflight.

## Historical source chronology

GitHub history for `research/runtime_architecture_switching/src/agent/ollama_config.py` shows:

- Before 18:10:58 UTC on 2026-12-23, the configuration exposed the 16,384-byte hard ceiling but had no separate calibrated preflight threshold.
- Commit `ac47cdc17d2a` (18:10:58 UTC), message `feat(qwen): add calibrated request preflight threshold`, introduced the explicit 15,000-byte setting.
- Commit `a5eed0f0f51c` (18:11:01 UTC) added the early-rejection behavior to the request-budget helper.
- Commit `923162055c63` (18:13:50 UTC) updated the pilot launcher to apply Protocol 1.2 preflight validation and preserve retryable output paths.

Run 2 failed before these threshold changes. Run 1 failed after them. This chronology explains the observed difference and is consistent with the run artifacts.

## Retrospective usage reconciliation

The current ledger implementation was used to read the original SQLite databases without modifying them:

- Run 1: one generation with known usage (2,935 input / 135 output tokens). The 15,852-byte second request was rejected during preflight and did not generate.
- Run 2: two generations with known usage (6,164 input / 325 output tokens combined). The second generation exceeded the 3,072 input-token per-call ceiling by 157 tokens.

Both experiments correctly remain failed. In both records, `attempt_usage_status=complete_for_recorded_attempts` means usage is known for every recorded generation attempt; `usage_reconciliation_status=incomplete` means the overall experiment did not complete. These fields describe different things and are not contradictory.

## Current safeguards observed in source

The current pilot launcher validates the configured preflight threshold against the pinned 15,000-byte value. The current Ollama configuration defaults the threshold to 15,000 bytes, and the budget helper rejects requests above that threshold before dispatch. Offline tests cover 15,001, 15,852, 16,384, and 16,385 bytes, distinguishing the calibrated threshold from the hard ceiling.

The current pilot configuration also explicitly records both limits:
- `max_preflight_request_bytes_per_call = 15000`
- `max_request_bytes_per_call = 16384`

This is the intended current configuration, not a claim that the earlier Run 2 used it.

## Interpretation and next gate

1. Classify Run 2 as a pre-calibrated-threshold implementation run; do not compare its preflight behavior as though the 15,000-byte rule were active.
2. Retain Run 1 as evidence that the calibrated preflight gate rejected the 15,852-byte request before generation.
3. Do not alter either historical run, retroactively relabel it as protocol-compliant, or replay the failed task.
4. Before any future inference, verify the exact source revision, configuration digest, effective request limits, and runtime provenance are persisted together for each run.
5. Any future run remains subject to the applicable protocol approval and explicit execution authorization.

This audit is documentation only. It makes no change to the frozen sampling manifest, model, token ceilings, request thresholds, or experiment data.
