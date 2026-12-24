# RACE Airline Feasibility Evidence Matrix

**Status:** Offline/scripted feasibility evidence only — NOT a frozen protocol; NO confirmatory inference authorization.  
**Branch:** `research/race-self-recovery`  
**τ-bench source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`

## Purpose and interpretation

This matrix consolidates the current user-reported local validation for Tasks 19, 39, and 42. These checks are deterministic native/tool-boundary fixtures. They do not represent Qwen-driven task trajectories, independent benchmark samples, or confirmatory trials. A passed scripted lifecycle evaluator result is not interchangeable with model-driven task success.

## Evidence inventory

| Task | Scripted native lifecycle | Ambiguous two-world C3/C4 | Verified continuation | Fail-closed continuation | Current interpretation |
|---|---|---|---|---|---|
| 19 | Implemented; lifecycle script exists; user-reported local pass not recorded in current evidence log | User-reported pass; committed → VERIFIED/CONTINUE, no-commit → NOT_VERIFIED/STOP | Not a multi-mutation continuation fixture | Not separately implemented | Compact single-mutation feasibility fixture |
| 39 | User-reported pass; reward 1.0; 14/14 calls; 3 cancellations; 4 protected records unchanged | User-reported pass; matched committed/no-commit worlds; C3/C4 parity | User-reported pass; first committed write VERIFIED/CONTINUE; two separately authorized writes each once; 7/7 calls | User-reported pass; NOT_VERIFIED/STOP; no downstream writes; 3/3 calls | Rich multi-mutation fixture with 4 negative controls; native seat-release limitation |
| 42 | User-reported pass; reward 1.0; 14/14 calls; 2 cancellations; 5 non-target records unchanged | User-reported pass; matched committed/no-commit worlds; C3/C4 parity | User-reported pass; second distinct authorized write proceeds after verified first; 5/5 calls | Not separately implemented | Independent multi-mutation feasibility fixture |

## What the current evidence supports

1. The pinned native airline cancellation path can be exercised in deterministic scripted lifecycles for Tasks 19, 39, and 42.
2. In the tested fixtures, C3 and C4 receive matched observations and call ceilings and make the same VERIFIED/CONTINUE or NOT_VERIFIED/STOP decisions.
3. Task 39 and Task 42 demonstrate that a verified first mutation can be followed by a distinct, separately authorized mutation without replaying the first dispatch.
4. Task 39 demonstrates a fail-closed continuation path: when the first write did not commit and its response was lost, neither later authorized write is dispatched.
5. The current evidence therefore supports feasibility and policy/state parity, not task-success superiority for RACE over C3.

## What it does not support

- No Qwen-driven task trajectories or model-backed task-success estimates.
- No confirmatory benchmark trials, statistical power, generalization, or population-level claims.
- No claim that RACE outperforms the matched verify-before-retry baseline on task success.
- No proof of seat-inventory restoration, external payment settlement, or complete airline side effects. The pinned native cancellation implementation logs that seat release is not implemented.
- No evidence that read-then-write cancellation retry is safe; the operation is non-idempotent and lacks an atomic compare-and-set/idempotency contract.
- No generalization to arbitrary tools, domains, concurrent actors, or multi-agent architecture switching.

## Cross-task commonality and limitations

The three tasks exercise the same airline `cancel_reservation` mutation and closely related reconciliation semantics. They are not three independent mutation types. Tasks 39 and 42 add multi-mutation workflow context, but repeated cancellation actions within one task do not create independent task samples. Treat task as the primary sampling unit and replicates as nested within task.

The present C3/C4 implementation intentionally shares the verifier, evidence, conservative operation contract, and resource ceilings. Decision parity is expected. The potentially differentiating RACE contribution must be operationalized as runtime assurance properties such as journal completeness, dispatch/evidence provenance integrity, enforcement of hard budgets, and safe-action agreement. Those outcomes need frozen definitions and adversarial validation before a confirmatory study.

## Remaining gates before protocol freeze

- [ ] Reconcile every script and user-reported run against exact branch commit and preserve machine-readable outputs as research artifacts.
- [ ] Finish independent source audit of the cancellation implementation and document the exact limits of its postcondition.
- [ ] Select the primary measurable RACE assurance claim; do not use a vague bundle of runtime features as the contribution.
- [ ] Define the C4 assurance metric and a C5 ablation that isolates it without weakening safety.
- [ ] Complete adversarial tests for dispatch/evidence binding, duplicate/missing journal events, stale evidence, budget exhaustion, and conflicting observations.
- [ ] Confirm task eligibility and determine whether Tasks 19, 39, and 42 are sufficiently independent and representative; do not assume three tasks provide statistical adequacy.
- [ ] Freeze task manifest, fault construction, prompts, local Qwen tag/digest, Ollama/runtime settings, budgets, evaluator, outcome taxonomy, sample size, paired analysis, and exclusions.
- [ ] Obtain explicit user approval before any model-backed pilot or confirmatory execution.

## Next research action

The next work should be **assurance-claim operationalization**, not another happy-path cancellation script: define exactly what journal completeness and dispatch/evidence provenance mean, inject adversarially malformed or mismatched records in offline tests, and quantify whether the RACE runtime rejects them while the policy-only C3 baseline has no equivalent audit guarantee. Preserve identical task evidence and decisions; do not manufacture task-success differences.


## Adversarial journal-integrity implementation (2026-12-24)

The journal reader now rejects malformed or cross-run records before deriving
dispatch completeness. Added structural checks for:
- strictly integer, contiguous sequence numbers (booleans are not accepted);
- non-empty run and task identities;
- stable run/task identity throughout one journal;
- object-shaped event payloads.

Added adversarial tests for orphan terminal events, duplicate terminal events,
cross-task record mixing, boolean sequence values, and malformed payloads.
Existing dispatch lifecycle checks continue to reject duplicate dispatch IDs
and terminal events without exactly one open dispatch.

**Validation status:** implementation is committed; local pytest validation is
pending. These tests exercise offline journal parsing only. They do not yet
test dispatch/evidence binding in the live adapter, stale reconciliation
evidence, or budget exhaustion under model-driven execution.


### Dispatch/evidence provenance hardening (2026-12-24)

The cancellation baseline now carries the mutation `dispatch_id` that caused
it to be captured. Reconciliation requires both the baseline's originating
dispatch identity and the current mutation dispatch identity to match before
issuing the read-only observation. A mismatch is journaled as
`reconciliation_baseline_dispatch_rejected` and rejected before another tool
call or budget reservation. An offline adversarial test supplies a valid
baseline from dispatch A while asking to reconcile dispatch B.

**Validation status:** implementation committed; local test execution pending.


### Single-use reconciliation evidence (2026-12-24)

The cancellation reconciliation observer now requires the baseline observation ID
in addition to its digest and originating mutation dispatch ID. Each baseline
observation ID can be consumed only once per observer instance. Reuse is
journaled as `reconciliation_baseline_reuse_rejected` and rejected before
another read-only tool call or budget reservation. The adversarial test verifies
that a second verification attempt using the same baseline performs no new
environment call and consumes no additional budget.

**Validation status:** implementation committed; local test execution pending.


### Reconciliation journal lifecycle validation (2026-12-24)

The journal analyzer now validates read-only reconciliation observation lifecycles:
each baseline/reconciliation dispatch must have a unique observation ID and
dispatch ID, and each terminal receipt must match exactly one prior dispatch
with the same observation and dispatch identities. Orphan receipts, duplicate
receipts, and cross-dispatch receipts are rejected. Three offline adversarial
parser tests cover these cases.

**Validation status:** implementation committed; local pytest validation pending.


### Budget exhaustion and baseline preservation (2026-12-24)

Review found that baseline evidence was marked consumed before the observer
reserved its read-only reconciliation call. That would unnecessarily burn
otherwise valid evidence when the shared tool budget blocked the read. The
consumption point now occurs only after successful budget reservation and
before dispatch. A regression test exhausts the budget after baseline capture,
confirms no read or evidence consumption occurs, then restores available budget
and confirms the same baseline can be used once.

**Validation status:** fix and regression test committed; local pytest pending.


### Stale baseline integrity test (2026-12-24)

Added an adversarial test that mutates the captured baseline snapshot after
capture while retaining its original observation ID and SHA-256 digest. The
observer must reject the altered snapshot before another native read or budget
reservation, journal `reconciliation_baseline_integrity_rejected`, and leave
the baseline unconsumed. This tests tamper/staleness detection of the supplied
snapshot; it does not establish freshness against concurrent external state
changes between capture and mutation.

**Validation status:** test committed; local pytest validation pending.

### Read-only reconciliation side-effect guard (2026-12-24)

The cancellation reconciliation observer now compares native benchmark DB
fingerprints immediately before and after its registered READ-only observation.
If either available DB hash changes during that call, the observation is retained
for audit but its postcondition result is forced to INCONCLUSIVE and a
`reconciliation_read_only_violation` event is journaled. A regression test
uses a deliberately state-mutating fake READ tool that returns an otherwise
valid cancelled reservation; the observer must not accept that result as
VERIFIED.

This is a detection guard, not an atomicity guarantee. It cannot detect
non-database side effects, changes hidden from the available fingerprint
functions, or races outside the observation interval. Concurrent changes
between baseline capture and mutation still require an atomic version/CAS or
idempotency contract to resolve safely.

**Validation status:** implementation and adversarial test committed; local
pytest validation pending.

The read-only side-effect guard also fails closed when pre/post DB fingerprints
cannot be obtained or contain no comparable hash: the observation is marked
INCONCLUSIVE and `reconciliation_fingerprint_unavailable` is journaled. This
prevents a missing fingerprint from being interpreted as evidence of no state
change. This remains limited to the benchmark DB surfaces exposed by the
fingerprint API.

The retail `get_order_details` reconciliation path now applies the same
fail-closed fingerprint rule as airline cancellation: changed fingerprints or
unavailable fingerprints produce INCONCLUSIVE rather than accepting the
snapshot. Retail reconciliation dispatch and terminal journal events also
carry a generated dispatch ID so they satisfy the journal's dispatch/receipt
matching invariant. A focused adversarial test covers a read-only retail
observation that mutates the benchmark DB fingerprint.

Fingerprint availability is now checked per DB surface: a hash surface must be
present both before and after, or absent in both snapshots. A surface appearing
or disappearing across the observation interval makes the comparison
INCONCLUSIVE; another available surface cannot mask that inconsistency.
