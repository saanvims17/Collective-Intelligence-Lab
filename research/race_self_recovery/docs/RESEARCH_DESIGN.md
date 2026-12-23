# Research Design

**Status:** Working proposal. Literature gap and novelty are not established.

## Research question
Can execution-state-aware failure detection, diagnosis and recovery orchestration improve end-to-end reliability in multi-agent LLM systems compared with conventional execution and fixed recovery strategies?

## Aim
Design and experimentally evaluate a framework that monitors observable multi-agent execution, identifies failures, diagnoses their causes, selects corrective workflows and verifies outcomes.

## Objectives
1. Define an operational failure taxonomy.
2. Represent observable execution state and provenance.
3. Detect failures using deterministic, auditable signals.
4. Diagnose category, source, severity and downstream impact.
5. Select among retry, continue, rollback, reassignment, replanning, architecture switching and stop.
6. Verify recovery against task/environment success criteria.
7. Evaluate reliability gains, false interventions, recovery harm and resource overhead.

## Research questions
- RQ1: Which failure modes occur in selected multi-agent task environments?
- RQ2: How accurately can observable execution-state signals detect them?
- RQ3: Does diagnosis improve recovery selection over fixed rules?
- RQ4: Does state-aware recovery improve final task success compared with no recovery and fixed recovery?
- RQ5: What are the resource costs and recovery-induced harms?
- RQ6: Which failure categories and execution states are recoverable?

## Intended contributions (subject to validation)
A reproducible failure taxonomy and injection protocol; an observable execution-state representation; a state-aware recovery workflow selector with explicit safety constraints; and an empirical evaluation of detection, diagnosis, recovery effectiveness and overhead. These are intended contributions, not verified novelty claims.

## Definitions
- Failure: verifiable violation of a task, tool, schema, evidence or execution invariant.
- Anomaly: suspicious signal that may indicate failure but is not confirmed.
- Diagnosis: classification of failure source and affected state.
- Recovery: intervention intended to restore safe, useful progress.
- Recovery success: original task success criteria are met after intervention.
- Recovery-induced harm: intervention makes a viable execution fail or degrades its outcome.
- State-aware: recovery selection uses structured observable execution state, not only a generic retry count.

## Outcomes
Primary: task-level correctness/success after intervention.
Secondary: detection precision/recall/F1, diagnosis accuracy, recovery success, recovery-induced harm, detection latency, recovery latency, token usage, model/tool calls, evidence validity and unsupported-claim rate.

Do not assume recovery always helps. Report false positives, missed failures, unnecessary interventions, unrecoverable cases and negative results.
