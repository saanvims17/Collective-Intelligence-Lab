# Initial Failure Taxonomy

**Status:** Draft for annotation and pilot validation.

| Category | Operational definition | Observable signals | Candidate recovery |
|---|---|---|---|
| reasoning | Output violates task logic or independently checkable constraints | Invalid intermediate result; failed verifier | Replan, reassign, rollback |
| communication | Required information is lost or corrupted across a handoff | Missing required fields/evidence IDs; invalid transfer schema | Reconstruct handoff, restore checkpoint |
| coordination | Agents perform incompatible or conflicting actions | Contradictory structured claims; duplicate ownership | Resolve conflict, reassign, replan |
| tool_execution | Tool call fails or outcome is invalid/unknown | Exception, timeout, invalid response | Verify state, safe retry, alternative tool |
| progress | Execution repeats without measurable advancement | Repeated state signature; no completed subtask progress | Replan, rollback, stop |
| aggregation | Final synthesis violates evidence or consistency constraints | Unsupported citation; unresolved contradiction | Re-aggregate, verify |

## Annotation rules
1. Label only failures supported by an external invariant, benchmark evaluator, deterministic validator or manually audited trace.
2. Keep anomaly separate from confirmed failure.
3. Record the earliest observable detection point.
4. Record failure origin separately from downstream propagation.
5. Multiple labels may apply; identify one primary failure and optional secondary effects.
6. Agent disagreement is not itself a failure.
7. Agent confidence and agreement are not ground truth.
8. A timeout does not prove an external operation failed; it may have completed.
9. Do not label outputs incorrect solely because they differ from another agent.
10. Evaluator annotations must never be exposed to agents.

Required annotation fields: task_id, run_id, event_id, failure_id, category, primary_or_secondary, injected_or_natural, confirmed_or_suspected, ground_truth_source, first_detectable_event, affected_agents, severity, safe_recovery_options, annotation_notes.
