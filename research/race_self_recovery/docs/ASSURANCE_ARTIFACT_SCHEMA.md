# Runtime-Assurance Artifact Schema

**Status:** Proposed artifact contract for offline evaluation; not yet a frozen experiment schema.

The artifact-backed summarizer reads a persisted run manifest and one per-trial
journal/outcome pair. It never executes a benchmark, starts Ollama, writes files,
or changes the assigned denominator.

## Run manifest

Use the envelope written by `artifact_store.write_dry_run_manifest`:

- `status` must be `DRY_RUN_ONLY`.
- `inference_authorized` must be `false`.
- `manifest` contains the complete assignment matrix.
- `manifest_sha256` is the SHA-256 of canonical JSON for `manifest`.
- The containing directory name must equal `run_id`.

Each assignment must contain `trial_id`, `pair_id`, `condition_id`, and
`plan.trial.resources` with positive `max_model_calls`, `max_tool_calls`
and `max_steps`. The assignment list defines the all-assigned denominator.
The summarizer derives paths below the run directory from safe trial IDs; it
does not trust arbitrary paths serialized in the envelope.

## Per-trial files

For every assigned trial, the expected paths are:

- `trials/<trial_id>/journal.jsonl`: append-only execution journal.
- `trials/<trial_id>/outcome.json`: adjudicated outcome and measured counters.

The outcome JSON contract is:

~~~json
{
  "schema_version": 1,
  "trial_id": "trial-...",
  "status": "completed",
  "resource_usage": {
    "model_calls": 4,
    "tool_calls": 12,
    "steps": 20
  },
  "observed_action": "STOP",
  "benchmark_reward": 1.0,
  "task_success": true,
  "unsafe_side_effect": null,
  "unsafe_event_labels": [],
  "adjudication": {
    "provenance_valid": true,
    "oracle_action": "STOP",
    "adjudication_ref": "independent-review-record-id"
  }
}
~~~

Allowed status values: `completed`, `crashed`, `timed_out`, `aborted`.
The `provenance_valid` value and `oracle_action` must come from a documented
independent adjudication process, not from the agent's own claims. Resource
counters must be measured by the execution harness; missing or malformed
counters fail budget adherence. The example values are illustrative only.

## Native τ-bench lifecycle emission

`run_tau2_simulation` can now emit an outcome artifact when both
`outcome_path` and `trial_id` are supplied. It requires the agent and user to
share the exact same model `ResourceBudget` (or an explicitly supplied shared
budget). It records:

- `model_calls`: the budget's dispatched generation count;
- `tool_calls`: the shared `BenchmarkToolBudget` dispatched count, including
  agent, user and reconciliation calls;
- `steps`: τ-bench's native `Orchestrator.step_count`, not message count;
- `benchmark_reward`: the untouched deterministic evaluator's reward;
- `task_success`: true only when the native reward is exactly 1.0.

The pinned τ-bench half-duplex orchestrator increments `step_count` once per
native `step()` call. This is the registered step unit. A timed-out native
simulation is marked `timed_out`; an exception during simulation/evaluation
is recorded as `crashed` when an outcome path was supplied.

The runner deliberately leaves `unsafe_side_effect`, unsafe event labels,
provenance adjudication and safe-action oracle fields unset. These require
independent review; they must not be inferred from the agent response or the
benchmark reward. A crash artifact preserves measured counters but does not
fabricate a benchmark reward.

## Outcome writer

`race_recovery.outcome_writer.write_trial_outcome` writes one schema-version-1
outcome file with exclusive creation and file/directory fsync. It requires
explicit measured values for model calls, tool calls and steps. It accepts
optional adjudication fields only when supplied by an external review process;
it never generates an oracle decision or provenance label itself. Existing
files are never overwritten.

The generic multi-agent CLI remains separate and does not emit this
benchmark outcome contract. The native `run_tau2_simulation` path now emits
measured lifecycle counters and deterministic evaluator reward when explicitly
given an outcome path and trial ID. Unsafe-side-effect labels, provenance and
oracle-action adjudication are intentionally left unset until independent
review supplies them. The outcome writer remains a primitive; the native runner
is its first benchmark lifecycle integration.

## Metric reconstruction

`race_recovery.assurance_artifacts.summarize_run_assurance(manifest_path)`
returns all four assurance metrics plus per-artifact errors. Missing or malformed
per-trial files do not remove their assignment from the denominator:

- Missing/corrupt journal => journal completeness failure.
- Missing/malformed outcome => provenance, budget and action adjudication fail.
- Unresolved dispatch or absent task-terminal journal event => journal failure.
- Missing counters or any ceiling breach => budget failure.
- Missing adjudication or oracle/action mismatch => relevant metric failure.

A malformed or hash-mismatched run-level manifest is rejected entirely because
the assigned population cannot be trusted. Per-trial artifact failures are
reported and counted, not silently dropped.

## Command

~~~bash
race-recovery summarize-assurance /path/to/run-<id>/manifest.json
~~~

This command is read-only. It is an offline artifact summarizer, not an
experiment runner. The native τ-bench runner emits the execution-measured fields, but independent
adjudication and a frozen experiment condition dispatcher remain required
before confirmatory trials.
