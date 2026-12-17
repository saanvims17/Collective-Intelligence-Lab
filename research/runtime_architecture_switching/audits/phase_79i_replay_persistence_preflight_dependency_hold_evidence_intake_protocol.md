# Phase 79I — Replay Persistence Preflight Dependency Hold and Evidence Intake Protocol

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Predecessor:** Phase 79H — Read-Only Preflight Authorization Request and Environment Evidence Plan.  
**Status:** Documentation-only dependency and evidence-intake record. No preflight or environment inspection performed.

## 1. Executive decision

Phase 79H defines a read-only repository/worktree/path preflight and a non-mutating target-environment inventory, but explicitly requires user authorization before either is performed. No such authorization or resulting evidence is present in this phase.

Therefore, the evidence-review portion originally proposed for Phase 79I cannot honestly be completed yet. This document records that dependency as a formal HOLD rather than inferring repository state or substituting the assistant's runtime environment for the user's target machine.

**Decision: HOLD — preflight evidence unavailable. NO-GO for implementation remains in force.**

This phase does not ask tools to inspect the repository worktree, inspect the user's machine, query filesystem state, create files, run tests, or probe SQLite/filesystem behavior.

## 2. Authoritative status at this phase

| Evidence item | Status | Permitted conclusion |
|---|---|---|
| Phase 79G consolidated contract | DOCUMENTED | Six-table synthetic slice and T1–T8 contract are specified. |
| Phase 79H read-only preflight plan | DOCUMENTED | Inspection scope and authorization request are specified. |
| Explicit authorization for read-only preflight | NOT ESTABLISHED | No operational permission may be inferred. |
| Repository branch/HEAD at execution time | NOT RECHECKED | Historical branch label is not proof of current checkout. |
| Current worktree status | UNKNOWN | Tracked modifications are unknown. |
| Current untracked files | UNKNOWN | Must be preserved and inspected only after authorization. |
| Current ignored files | UNKNOWN | Must be preserved and inspected only after authorization. |
| Proposed path collisions | UNKNOWN | Candidate paths are not confirmed available. |
| Target OS/filesystem | UNKNOWN | Do not infer from estimated user location or assistant runtime. |
| Target Python/SQLite versions | UNKNOWN | Requirements declarations do not prove installed versions. |
| Atomic no-replace publication | UNKNOWN | Requires platform-specific evidence and later capability verification. |
| File/directory durability | UNKNOWN | Requires platform-specific evidence and later capability verification. |
| SQLite composite FK behavior | UNKNOWN | Must be verified against pinned target SQLite. |
| Source implementation | NOT AUTHORIZED | No source changes. |
| Test creation/execution | NOT AUTHORIZED | No test changes or execution. |
| Database/artifact creation | NOT AUTHORIZED | No runtime writes. |

“UNKNOWN” and “NOT RUN” are deliberate evidence states, not failures and not proof that a capability is absent.

## 3. Why the original Phase 79I evidence review is blocked

A review must evaluate actual evidence artifacts. Phase 79H supplies a protocol but not observations. A plan cannot serve as evidence that the plan was executed.

The following substitutions are prohibited:
- Do not treat the GitHub branch name as proof of the user's local branch or HEAD.
- Do not treat a fetched GitHub file list as the local worktree state.
- Do not treat absence from tracked files as absence from untracked or ignored paths.
- Do not treat the assistant's container OS/filesystem as the user's development environment.
- Do not treat a Python package requirement as an installed interpreter or SQLite version.
- Do not treat API availability or documentation statements as proof of atomic publication or crash durability on the target filesystem.
- Do not claim a collision-free path until exact, case-folded, symlink, and import-name checks have been performed on the target repository.
- Do not claim readiness because the design document passes structural checks.

## 4. Evidence intake contract

Once read-only preflight is separately authorized and completed, the evidence package must be supplied or generated within that authorized scope.

### 4.1 Repository identity record

Required fields:
- repository full name;
- repository root identity;
- branch;
- HEAD commit;
- inspection timestamp and timezone;
- method used to identify the root and branch;
- any detached-HEAD or shallow-checkout condition.

Acceptance:
- all identity fields refer to one consistent checkout;
- no branch switch, fetch, checkout, or other mutation is needed to obtain them;
- ambiguous identity results in HOLD.

### 4.2 Worktree preservation record

Required fields:
- tracked modified paths;
- staged paths;
- untracked paths;
- ignored paths relevant to proposed roots;
- command/tool and scope used to inspect status;
- whether any unexpected mutation was detected.

Acceptance:
- pre-existing changes are recorded, not cleaned;
- no unrelated file content is copied into the report;
- secrets and sensitive paths are redacted;
- any uncertainty about ignored/untracked coverage results in HOLD.

### 4.3 Proposed-path collision record

Inspect the Phase 79G candidate source and test roots, including all parents. For each candidate:
- exact path exists or is absent;
- object type (file, directory, symlink, special);
- case-folded collision result;
- import/package collision result;
- test discovery/name collision result;
- untracked/ignored occupancy result;
- protected-path overlap result;
- disposition: CLEAR, COLLISION, or UNKNOWN.

A candidate path is CLEAR only if all relevant dimensions are verified. An absent tracked path alone is insufficient.

### 4.4 Target environment record

Required facts:
- user-confirmed target machine/environment label;
- OS and version;
- filesystem and mount facts for intended database/artifact parents;
- Python interpreter version and identity;
- SQLite library version;
- declared project constraints;
- intended DB/artifact parent path relationship;
- any known clock assumptions;
- source and confidence for each fact.

Do not include raw environment dumps, credentials, tokens, private keys, or unrelated personal files.

### 4.5 Evidence integrity

Each evidence item should carry:
- stable evidence ID;
- category;
- observed value or redacted result;
- source/method;
- observation timestamp;
- confidence label;
- scope and limitations;
- operator/approver context where relevant.

Evidence should be immutable after review. Corrections should create a superseding record with provenance rather than silently changing a prior observation.

## 5. Evidence classification and adjudication

Use exactly these classifications:

| Classification | Meaning |
|---|---|
| VERIFIED | Direct evidence obtained within the authorized scope supports the claim. |
| PARTIALLY VERIFIED | Some, but not all, required conditions are established. |
| UNKNOWN | Evidence is absent or insufficient. |
| NOT RUN | The check was not attempted. |
| BLOCKED | An authorization, safety, or dependency condition prevents the check. |
| FAILED | The check was performed and the requirement was not met. |

Do not collapse UNKNOWN, NOT RUN, BLOCKED, and FAILED into a single status.

For each proposed source/test path:
- CLEAR requires VERIFIED for all relevant collision dimensions.
- HOLD applies to UNKNOWN, NOT RUN, BLOCKED, or PARTIALLY VERIFIED.
- NO-GO applies to a verified protected-path conflict or an unsafe/destructive resolution requirement.

For environment facts:
- documentation-level support can establish a documented platform property;
- runtime-specific durability/atomicity guarantees remain unverified until a separately authorized capability test establishes them.

## 6. Re-entry criteria for the evidence review

The blocked evidence-review phase may resume only when all of the following are true:

1. Explicit user approval covers read-only repository/worktree/path inspection.
2. Explicit user approval covers the non-sensitive target-environment inventory, or the user supplies a trustworthy environment record.
3. The target repository checkout and target machine are identified.
4. The authorized inspection has actually completed.
5. Evidence covers tracked, untracked, and relevant ignored paths.
6. Proposed source/test paths have collision dispositions.
7. Protected files and untracked user work are preserved.
8. No write-based capability probe has been mixed into the read-only inspection.
9. The evidence report records limitations and UNKNOWN values honestly.

If one condition is missing, the result remains HOLD. Do not start source implementation as a workaround.

## 7. Post-evidence decision tree

### Outcome A — Read-only preflight clean, environment identified

Proceed to a new review of the additive implementation scope. This outcome permits only preparation of an implementation proposal. It does not authorize source or test changes.

### Outcome B — Path collision or untracked content overlap

Stop. Preserve the existing content. Return the exact collision and ask for a design decision. Do not rename, move, overwrite, or clean paths automatically.

### Outcome C — Environment identified, capability guarantees still unknown

Keep implementation on HOLD. Prepare a separate capability-test authorization request specifying disposable locations, permitted writes, fault-injection scope, and cleanup authority.

### Outcome D — Protected-path conflict or unsafe platform guarantee

NO-GO for the current implementation plan. Reassess whether an isolated alternative is possible without changing protected components. Do not weaken the integrity contract merely to pass the gate.

### Outcome E — User does not authorize preflight

Continue documentation-only research planning or pause this replay-persistence subtrack. Do not claim readiness, inspect through another route, or infer consent from “next”.

## 8. Separate future capability-test request

Even after read-only evidence is accepted, these operations remain separate:
- create a disposable SQLite database;
- execute migration DDL;
- verify foreign keys and composite foreign keys;
- test SQLite transaction and lock semantics;
- create temporary files and directories;
- test atomic no-replace artifact publication;
- test file and directory synchronization;
- inject crashes or uncertain acknowledgements;
- run any pytest module or fault-injection suite.

A future request must identify exact paths, test cases, write permissions, resource bounds, cleanup policy, and whether process termination is allowed. No such operation is authorized here.

## 9. Implementation scope remains frozen

If the gates are eventually passed, the proposed implementation remains exactly bounded by Phase 79G:
- six SQLite tables;
- one synthetic job and one partition;
- sequential attempts with fencing;
- T1–T8 transaction semantics;
- local immutable artifact publication;
- one OUTPUT_COMMITTED outbox event;
- eight proposed test modules.

No scheduler, multi-partition processing, distributed worker, dispatcher, release registry, garbage collector, live trace integration, provider call, or adaptive RAS runtime integration is added by this phase.

Protected components remain unchanged:
- existing experiment database and `ExperimentLedger`;
- checkpoint manager/schema;
- C1 executor and provider-agnostic interfaces;
- fixed `FourConditionRunner` and A/B/C/D design;
- budget and token accounting;
- OpenAI-specific executor, aggregator, and frozen pilot configuration;
- unrelated source, tests, configs, data, artifacts, untracked, and ignored files.

## 10. Relationship to the primary RAS research

The central research question is unchanged: can an orchestrator adaptively choose or switch execution architectures based on task requirements and runtime observations to improve reliability while controlling cost and risk?

Replay persistence is supporting offline evaluation infrastructure. This phase produces no runtime implementation, policy comparison, benchmark, or empirical result. The fixed C1/C2 causal study, recovery investigation, and adaptive RAS policy study remain distinct.

## 11. Final status and next step

**Phase 79I status: DOCUMENTATION COMPLETE; EVIDENCE REVIEW BLOCKED.**

- No repository preflight was performed.
- No target-environment inspection was performed.
- No filesystem or SQLite capability probe was performed.
- No source or test file was created or modified.
- No database, artifact directory, replay job, or dataset was created.
- No test, provider call, shadow session, pilot, benchmark, or experiment was run.

**Implementation decision: NO-GO remains unchanged.**

**Next phase, conditional on evidence:** Phase 79J — Replay Persistence Read-Only Preflight Evidence Review and Implementation-Scope Reconfirmation. It must be based on actual authorized evidence and must not be authored as a completed review before that evidence exists.

If preflight authorization is not granted, the replay-persistence subtrack remains on HOLD; other documentation work may continue without implying operational readiness.
