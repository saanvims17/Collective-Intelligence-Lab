# Literature Audit 5: Handoff Debt — The Rediscovery Cost When Coding Agents Take Over Interrupted Tasks

## Bibliographic details

- Authors: Dipesh KC and Anjila Budathoki
- Title: Handoff Debt: The Rediscovery Cost When Coding Agents Take Over Interrupted Tasks
- arXiv: 2606.02875
- Venue: EMNLP 2026
- Pages: 17110–17126
- DOI: 10.18653/2026.emnlp-main.738
- ACL Anthology: https://aclanthology.org/2026.emnlp-main.738/
- PDF: https://aclanthology.org/2026.emnlp-main.738.pdf
- Code: https://github.com/anjilab/agent-handoff-debt

## 1. Research problem

The paper introduces handoff debt: the rediscovery cost imposed on a successor agent when predecessor work is opaque or incomplete.

It argues that final task resolution alone cannot distinguish efficient continuation from expensive reconstruction of predecessor intent, edits, attempts, and validation evidence.

## 2. Experimental protocol

A predecessor agent begins a SWE-bench Verified task and is interrupted at deterministic observable events. The repository is frozen at the interruption point. A successor receives:
- The original task prompt.
- The checkpointed repository.
- One handoff view derived from the predecessor trajectory.

The successor must continue the task and pass official SWE-bench validation.

## 3. Handoff-point types

Three handoff points are used:
1. After first source edit.
2. After first validation result.
3. After first post-failure edit.

The post-failure point is the first source edit made after the first observed failed validation result.

Only 31 of 75 source tasks contain an eligible post-failure-edit handoff point. The study runs all detected handoff points rather than selecting only failed or promising states.

## 4. Handoff-state labels

The paper distinguishes:
- Needs completion: the checkpointed repository is unresolved and the successor must resolve it.
- Already solved; preserve: the checkpoint is already resolved and the successor must preserve that result.
- Existing behavior broken: the predecessor's edit regressed previously passing behavior and the successor must repair it.

There are 110 Needs completion points, 61 Already solved; preserve points, and 10 Existing behavior broken points.

## 5. Handoff views

Each takeover begins from the same checkpointed repository and original prompt. Only the handoff view changes.

1. Repository only: no explicit predecessor history; filesystem state alone is exposed.
2. Raw trace: predecessor event log, including commands, observations, edits, and failed attempts.
3. Summary notes: natural-language notes generated from the predecessor event timeline.
4. Structured notes: fixed continuation fields, including changed files, validation evidence, uncertainty, rollback risk, and verification.

The successor is instructed to treat handoff text as historical evidence, inspect the repository, and verify claims rather than blindly trust the predecessor.

## 6. Experimental scale and models

- Benchmark: SWE-bench Verified.
- Source tasks: 75.
- Handoff points: 181.
- Predecessor: Qwen3.6-27B in the main experiment.
- Successors: Qwen3.6-27B, Gemma-4-31B-it, Devstral-Small-2-24B-Instruct.
- Four handoff views per point.
- 724 takeover runs per successor.
- 2,172 takeover runs across three successors.

The paper also reports supplementary predecessor-family robustness experiments.

## 7. Metrics and controls

Primary outcome:
- Official SWE-bench task resolution after takeover.

Primary efficiency metrics:
- Cumulative prompt tokens.
- Agent events.

For each handoff point and successor, each context-bearing run is paired with the repository-only run. The checkpoint, predecessor trajectory, and successor model are held fixed; only the handoff view changes.

The study reports matched-run confidence intervals for efficiency reductions and solved-rate effects.

## 8. Main results

Across three successors:
- Context-bearing handoffs reduce median agent events by 20–59%.
- Cumulative prompt tokens decrease by 42–63%.
- Raw trace often gives the strongest solved-rate improvements.
- Summary and structured notes offer bounded alternatives to the large raw trace.

For Qwen-to-Qwen:
- Repository only: 46.4% solved, 99 median agent events, 1.63M prompt tokens.
- Raw trace: 52.5% solved, 41 events, 811k tokens.
- Summary notes: 51.4% solved, 53 events, 602k tokens.
- Structured notes: 50.8% solved, 55 events, 660k tokens.

Solved-rate improvements from notes are not statistically significant for Qwen and Gemma in the main matched comparisons. Efficiency reductions are more consistent.

## 9. Failure-conditioned results

The After first post-failure edit condition has particularly high rediscovery cost. The successor otherwise has to reconstruct what was tested, what failed, and why the predecessor changed the source file.

Repository-only successors require median costs of 122 agent events for Qwen-to-Qwen and 191 for Qwen-to-Devstral at these handoff points.

Context-bearing handoffs show solved-rate gains of up to 12.9 percentage points for Qwen-to-Qwen and 19.4 points for Qwen-to-Devstral in this condition.

Among Needs completion points, repository-only successors resolve 13.6–23.6%; context-bearing views raise the best reported completion rates to 23.6–28.2%.

## 10. Important trade-offs

Raw trace is informative but large and unbounded. Its median initial prompt is approximately 87k characters, compared with approximately 9.8k for summary notes and 10.0k for structured notes.

The paper notes that:
- Raw trace can reduce later exploratory turns.
- Summary notes can omit crucial evidence.
- Successors can over-trust predecessor interpretations.
- The best handoff format differs by successor model.
- Already-solved work and unresolved work are different takeover problems.

## 11. Cost and budget interpretation

The paper measures successor cumulative prompt tokens and agent events. These are rediscovery-effort metrics, not an equal post-switch compute-budget intervention.

The primary four-view comparison does not include a fresh-restart condition that discards both predecessor context and checkpointed repository progress.

Therefore, it does not directly answer whether a successor's context-bearing takeover beats a fresh restart under matched post-switch compute budgets and full end-to-end cost accounting.

## 12. Relationship to Handoff Intelligence

Already studied:
- Interrupting a predecessor and freezing a checkpoint.
- Failure-conditioned handoff points.
- Same-checkpoint comparisons across alternative handoff representations.
- Raw trace, summary, and structured notes.
- Successor recovery and validation.
- Correctness-state distinctions.
- Matched comparisons and efficiency metrics.

These cannot independently support a novelty claim.

## 13. Potentially distinct questions requiring verification

A possible distinction is the comparison of:
- Fresh restart from the original task.
- Successor takeover with no predecessor narrative.
- Successor takeover with selected predecessor state.
- Multi-agent successor recovery.

The comparison would need:
- A common first-stage checkpoint.
- Matched post-switch compute budgets.
- Full end-to-end cost including the first attempt.
- First-stage correctness strata.
- Wrong-to-right and right-to-wrong outcome analysis.

This is not yet verified as novel. The paper's existing fixed-checkpoint design and post-failure handoff analysis create substantial overlap.

## 14. Author-stated limitations

The authors identify:
- One OpenHands-style runtime.
- A 75-task SWE-bench Verified source pool.
- Single-run handoffs in the main study, with a smaller repeated-attempt robustness study.
- Official patch validation does not measure maintainability or broader human usefulness.

The paper does not claim that these limitations establish a gap in fresh-restart versus multi-agent escalation.

## 15. Audit conclusion

Handoff Debt directly studies interrupted coding-agent takeover, including post-failure checkpoints, same-checkpoint handoff-view ablations, structured continuation records, and correctness-state distinctions.

It substantially overlaps the proposed handoff-content and failure-conditioned recovery design.

A possible remaining research question is whether a multi-agent successor can outperform a fresh restart under matched post-switch budgets, when both are evaluated from the same completed first-attempt checkpoint and with first-stage correctness explicitly accounted for.

This remains a candidate distinction, not a verified novelty claim. Further prior-work audits are required.

## 16. Source-grounded evidence locations

Primary source: https://aclanthology.org/2026.emnlp-main.738.pdf

- Pages 1–2: motivation, protocol, handoff points, handoff-state labels.
- Pages 2–3: handoff views and experimental setup.
- Pages 3–6: results, matched comparisons, and failure-conditioned analysis.
- Pages 6–8: interpretation, related work, conclusion, and limitations.
- Appendix: note-generation settings, prompts, schema, robustness checks, and detailed breakdowns.
