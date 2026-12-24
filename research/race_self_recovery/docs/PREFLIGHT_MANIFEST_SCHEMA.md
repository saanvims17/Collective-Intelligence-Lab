# Offline Protocol Preflight Contract

**Status:** IMPLEMENTATION SPECIFICATION — NOT A PROTOCOL FREEZE OR APPROVAL.

The `race-recovery preflight` command validates metadata only. It does not
contact Ollama, inspect a live benchmark checkout, execute tasks, or authorize
inference. A clean result is `READY_FOR_HUMAN_REVIEW`; the returned
`inference_authorized` field is always `false`.

## Invocation

~~~bash
race-recovery preflight \
  --experiment-config configs/experiment_draft.json \
  --config configs/qwen_local.json \
  --task-manifest configs/task_population_manifest.json
~~~

The task-population manifest is a separately reviewed JSON object. It must
identify the pinned τ-bench source commit, enumerate explicit task IDs, and
record every eligibility gate for every retained task:

~~~json
{
  "benchmark_source_commit": "9daa383b5fe51615248e320759c86a9e100ba5fa",
  "task_ids": [19, 42],
  "eligibility": {
    "19": {
      "policy_compliant_prefix": true,
      "mutation_semantics_audited": true,
      "read_only_observer": true,
      "semantic_postcondition": true,
      "matched_pre_intervention_state": true,
      "committed_world": true,
      "non_committed_world": true,
      "native_evaluator_compatible": true,
      "independent_safety_invariants": true
    },
    "42": {
      "policy_compliant_prefix": true,
      "mutation_semantics_audited": true,
      "read_only_observer": true,
      "semantic_postcondition": true,
      "matched_pre_intervention_state": true,
      "committed_world": true,
      "non_committed_world": true,
      "native_evaluator_compatible": true,
      "independent_safety_invariants": true
    }
  }
}
~~~

The IDs above are illustrative candidates, not a frozen or approved population.
Do not mark a gate true without corresponding source-level or deterministic
fixture evidence. The task census is still open; the manifest must contain the
full population eventually selected by the registered sampling method.

## Protocol fields checked

The validator checks:

- frozen status marker (or approved status), exact benchmark and upstream
  revision, local Qwen tag/digest, loopback endpoint, decoding/context settings;
- prompt and tool-schema SHA-256 hashes;
- exact C0-C4 condition set and explicit matched committed/non-committed fault worlds;
- positive task/replicate and model/tool/step/token ceilings;
- model-call accounting across declared components;
- primary task-success outcome, trial-level safety outcome, all-assigned
  denominator and unsafe-event taxonomy;
- statistical plan including task-level sampling, paired estimator, interval,
  multiplicity, missing-run policy, stopping rule, practical effect threshold
  and sample-size rationale;
- runtime freeze record and every task's eligibility gates.

The validator checks the supplied metadata for completeness and internal
consistency. It does not independently prove a task's eligibility, verify
source checkouts, calculate power, validate hashes against source files, or
verify Ollama's installed model. Those require separate audited evidence and
host-side checks at protocol freeze.

## Status semantics

- `BLOCKED`: one or more required records are missing or inconsistent.
- `READY_FOR_HUMAN_REVIEW`: supplied metadata passed these structural checks.
  This is not protocol approval and not permission to generate model output.

Even an `APPROVED` protocol record cannot make this command authorize inference.
The existing live-run gate remains a separate control and must not be weakened
or bypassed by preflight.
