# Phase 79H — Replay Persistence Read-Only Preflight Authorization Request and Environment Evidence Plan

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Authority:** Phase 79G consolidated contract; Phase 79B environment decision record; Phase 79A authorization separation.  
**Status:** Documentation-only authorization request. No repository preflight, environment probe, source change, test, database, or artifact operation was performed.

## 1. Executive decision

Phase 79G consolidated the synthetic replay-persistence vertical-slice contract and retained a NO-GO decision for implementation. Phase 79H converts the remaining unknowns into a bounded, evidence-producing authorization request.

**Requested next authorization:** permission for a read-only repository/worktree/path preflight and a separately scoped, non-mutating target-environment inventory.

This document does not assume that such permission has been granted. No inspection command is executed by this phase.

| Activity | Phase 79H status |
|---|---|
| Define read-only repository preflight | COMPLETE |
| Define target-environment evidence requirements | COMPLETE |
| Define protected-path collision checks | COMPLETE |
| Define evidence and stop conditions | COMPLETE |
| Execute repository preflight | NOT PERFORMED |
| Inspect user's target environment | NOT PERFORMED |
| Run SQLite/filesystem capability probes | NOT PERFORMED |
| Create or edit source/tests | NOT AUTHORIZED |
| Execute tests or fault injection | NOT AUTHORIZED |
| Create database/artifact directories | NOT AUTHORIZED |
| Run replay, shadow, pilot, or experiment | NOT AUTHORIZED |

The requested preflight is limited to observation and reporting. It cannot create files, install packages, change configuration, clean the worktree, run migrations, or invoke application code.

## 2. Research boundary

The primary research question remains whether a runtime orchestrator can detect deterioration or opportunity during task execution and select an alternative architecture when the expected benefit justifies switching cost and risk.

Replay persistence is supporting infrastructure for deterministic offline evaluation. It is not the RAS policy, an adaptive orchestrator, or evidence of research effectiveness.

The following remain separate:
1. Fixed C1-to-C2 A/B/C/D causal intervention.
2. Partial-execution recovery investigation.
3. Adaptive RAS policy evaluation.
4. Replay persistence and offline dataset/replay infrastructure.

No result from this readiness phase may be represented as an experiment, implementation, or empirical validation.

## 3. Authorization requested

### 3.1 Repository read-only preflight

The requested scope is limited to:
- identify repository root, current branch, and HEAD commit;
- inspect tracked working-tree changes;
- list untracked files;
- inspect ignored paths relevant to proposed targets, without reading unrelated sensitive content;
- inspect proposed target paths and parent directories;
- identify file/directory/symlink collisions, case-folding collisions, and import/module-name collisions;
- verify protected paths are not included in the proposed change set;
- record only the minimum metadata needed to establish path ownership and collision status.

The preflight must not:
- checkout, switch, reset, clean, stash, rebase, merge, pull, or fetch;
- alter the index or worktree;
- delete, rename, move, overwrite, chmod, or touch files;
- generate caches, bytecode, logs, lock files, or reports inside the repository;
- run Python imports, application modules, pytest, migrations, scripts, or hooks that may write;
- inspect or expose secrets, credentials, environment-variable values, private datasets, or unrelated file contents.

If a command's read-only behavior cannot be established, do not run it. Record the check as NOT VERIFIED and stop that sub-check.

### 3.2 Target-environment inventory

The target environment must be explicitly identified as the user's intended development/runtime machine, not inferred from the assistant's execution container or an unrelated machine.

Requested non-mutating facts:
- operating system and version;
- filesystem type and mount characteristics for the intended database and artifact parent paths;
- Python interpreter version and executable identity;
- SQLite library version reported by the interpreter without creating a database;
- project-declared Python/SQLite constraints from already tracked configuration;
- whether the proposed database and artifact parent paths exist, and their filesystem relationship;
- path case-sensitivity behavior if reliably known from OS/filesystem documentation or existing environment facts;
- available disk-space metadata only if a read-only query is approved and does not expose unrelated user data.

Do not install, upgrade, downgrade, or import additional packages. Do not create a temporary database or file to discover capabilities. A capability that cannot be established without a write probe remains UNKNOWN and is carried forward to a separately authorized test plan.

## 4. Preflight identity and evidence record

Every evidence report must identify:
- repository full name;
- branch and HEAD commit;
- inspection date/time and timezone;
- machine/environment label supplied or confirmed by the user;
- tool/command used, where applicable;
- whether the operation is observational and non-mutating;
- exact paths inspected, with sensitive path components redacted where necessary;
- observed result;
- confidence: VERIFIED, PARTIALLY VERIFIED, UNKNOWN, or NOT RUN;
- any limitation or ambiguity.

Do not record credential values, tokens, private keys, complete environment dumps, or raw secret-bearing configuration. A statement that a variable exists is sufficient if presence is relevant; its value is not.

Evidence from one machine must not be silently applied to another. Repository metadata and environment metadata must be kept distinct.

## 5. Repository path manifest to inspect

The Phase 79G consolidated design proposes the following additive source root:

`research/runtime_architecture_switching/src/ras_replay/`

Proposed source modules:
- `__init__.py`
- `canonical.py`
- `models.py`
- `errors.py`
- `schema.py`
- `sqlite_store.py`
- `leases.py`
- `artifacts.py`
- `service.py`
- `config.py`

Proposed test root:

`research/runtime_architecture_switching/tests/ras_replay/`

Proposed test modules:
- `test_canonical_identity.py`
- `test_sqlite_schema.py`
- `test_sqlite_idempotency.py`
- `test_leases_fencing.py`
- `test_local_artifacts.py`
- `test_atomic_output_commit.py`
- `test_persistence_isolation.py`
- `test_job_terminal_states.py`

These are candidate paths, not verified existing paths. The earlier Phase 79D candidate manifest could not be relied upon as a verified source of exact paths in this phase; therefore the Phase 79G consolidated inventory is the inspection target. The preflight must discover actual current-tree conditions rather than assume these paths are free.

### 5.1 Required collision checks

For each proposed path and every parent directory:
1. Exact path existence.
2. Existing file versus directory type.
3. Symlink or other special-file status.
4. Case-folded path collision on case-insensitive filesystems.
5. Python import-name collision with existing modules/packages.
6. Test module-name collision and pytest discovery ambiguity.
7. Namespace-package or `__init__.py` interaction.
8. Existing untracked/ignored content at or below proposed roots.
9. Parent-directory ownership and unexpected repository conventions.
10. Whether a proposed source/test path would overlap protected content.

A proposed path is not considered available merely because it is absent from the tracked-file listing. Untracked and ignored content must also be considered.

### 5.2 Stop conditions

Stop the preflight and request review if:
- repository root or branch is ambiguous;
- worktree status cannot be inspected without mutation;
- an untracked or ignored file occupies a proposed path;
- a path is a symlink or special file whose target/semantics are unclear;
- case-folding or import collision cannot be resolved;
- any protected file/path is proposed for modification;
- the inspection would expose secrets or unrelated private content;
- any command unexpectedly changes repository state.

No automatic cleanup or path renaming is permitted.

## 6. Protected repository inventory

The following are explicitly protected from this proposed replay-only change:

- existing `database.py`, its database schema, and `ExperimentLedger`;
- task-checkpoint manager and checkpoint schema;
- C1 sequential executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D treatment semantics;
- shared budget guard and token accounting;
- OpenAI-specific executor and aggregator;
- frozen OpenAI pilot configuration and pilot artifacts;
- all unrelated research, source files, tests, configurations, datasets, and generated artifacts;
- all pre-existing untracked and ignored files.

The preflight is observational. It does not authorize edits to any protected item, even if an apparent inconsistency is discovered.

## 7. Environment evidence matrix

| ID | Required fact | Permitted evidence method | If unavailable |
|---|---|---|---|
| ENV-01 | Target machine identity | User-confirmed environment label | UNKNOWN; ask before environment-specific work |
| ENV-02 | OS/version | Read-only system metadata | UNKNOWN |
| ENV-03 | Filesystem/mount type | Read-only metadata for intended parent paths | UNKNOWN; no write probe |
| ENV-04 | Python version | Interpreter version query only | UNKNOWN |
| ENV-05 | SQLite library version | Version metadata query without DB creation | UNKNOWN |
| ENV-06 | Declared dependency constraints | Read tracked project configuration only | UNKNOWN if configuration is ambiguous |
| ENV-07 | DB/artifact path relationship | Read-only path resolution/metadata | UNKNOWN if paths do not yet exist |
| ENV-08 | Atomic no-replace publication | Existing platform documentation or previously established evidence | Requires separately authorized capability test |
| ENV-09 | File and directory durability | Platform documentation or established evidence | Requires separately authorized capability test |
| ENV-10 | SQLite FK/composite-FK behavior | Pinned SQLite documentation/version evidence | Requires separately authorized disposable-DB test |
| ENV-11 | Journal/synchronous semantics | Project declaration or documented configuration, not inferred | Requires separately authorized DB capability test |
| ENV-12 | Clock precision/jump assumptions | Platform documentation and declared design policy | UNKNOWN until reviewed |
| ENV-13 | Input/payload/worker/retry bounds | Proposed configuration contract and explicit values | Must be fixed before implementation |
| ENV-14 | Migration checksum fixture | Exact committed migration bytes after implementation approval | Pending; no migration file exists by virtue of this document |

The environment inventory must not claim that a capability is verified merely because the relevant API or setting exists. Atomicity and durability guarantees require evidence applicable to the actual target filesystem and runtime.

## 8. SQLite and filesystem capability tests are a later authorization layer

The following are not part of the read-only preflight because they require creating or mutating temporary resources:
- SQLite schema creation and migration;
- composite foreign-key enforcement tests;
- concurrent writer/lock contention tests;
- transaction rollback and crash/fault-injection tests;
- atomic no-replace publication tests;
- file fsync and directory fsync tests;
- concurrent artifact publication tests;
- uncertain-acknowledgement simulation;
- stale-generation commit rejection against a disposable database.

These tests require a separate written authorization specifying:
- exact temporary root and cleanup boundary;
- allowed database and artifact writes;
- target environment;
- exact test list;
- resource/time limits;
- whether fault injection or process termination is permitted;
- explicit cleanup authorization, if cleanup is desired.

No such tests are authorized by Phase 79H.

## 9. Read-only preflight execution sequence (proposed)

When separately authorized, the operator should follow this order:

1. Confirm the exact repository and target machine.
2. Record branch and HEAD without changing either.
3. Capture tracked/untracked/ignored status.
4. Enumerate proposed source and test paths and their parents.
5. Check exact, case-folded, symlink, and module-name collisions.
6. Compare the proposed paths against the protected inventory.
7. Collect only approved OS/Python/SQLite/filesystem metadata.
8. Mark each environment item VERIFIED, PARTIALLY VERIFIED, UNKNOWN, or NOT RUN.
9. Re-check repository status and HEAD to detect accidental changes.
10. Produce a read-only evidence report outside the repository unless the user separately authorizes a documentation commit.

If any mutation is detected, stop. Do not attempt to restore, reset, or clean the tree. Preserve evidence and report the observed state.

## 10. Decision rules after preflight

### GO to a further design review

Only if:
- repository and branch identity are unambiguous;
- no unresolved target-path collisions exist;
- all protected paths remain untouched;
- worktree/untracked/ignored state is documented;
- target environment is identified;
- no sensitive data was exposed;
- every unresolved capability is explicitly listed.

A GO at this stage means only that a bounded implementation proposal can be reviewed. It is not implementation authorization.

### HOLD

Use HOLD when:
- environment identity is unknown;
- filesystem or SQLite guarantees are undocumented;
- target path collisions need user decisions;
- project constraints are ambiguous;
- any proposed path overlaps existing user work;
- inspection scope cannot be kept read-only.

### NO-GO

Use NO-GO if:
- a protected component would need modification;
- safe additive isolation cannot be established;
- the required guarantees cannot be met on the target platform;
- the only way forward would be destructive cleanup or unauthorized mutation.

## 11. Authorization separation

The following approvals are independent and must not be inferred from one another:

| Activity | Authorization after Phase 79H |
|---|---|
| Read-only repository/worktree/path preflight | Requires explicit user approval |
| Read-only target-environment inventory | Requires explicit user approval |
| SQLite/filesystem write capability probes | Separate explicit approval |
| Source implementation | Separate explicit approval |
| Test-file creation | Separate explicit approval |
| Test execution/fault injection | Separate explicit approval |
| Temporary database/artifact creation | Separate explicit approval |
| Replay job/dataset construction | Separate explicit approval |
| Provider calls/live traces | Separate explicit approval |
| Shadow sessions/pilots/benchmarks/experiments | Separate explicit approval |

Approval for the read-only preflight does not authorize SQLite or filesystem write probes. Approval for source changes does not authorize tests. Approval for test creation does not authorize test execution. “Next” continues the documentation roadmap only.

## 12. Requested decision from the user

The next operational decision, if the user wishes to move beyond documentation, is narrowly scoped:

**Do you authorize a read-only inspection of the repository worktree, proposed target paths, and non-sensitive target-environment metadata, with no file writes, no test execution, no database creation, no filesystem capability probes, and no changes to tracked, untracked, or ignored files?**

Until explicit approval is given, all operational checks remain NOT RUN.

## 13. Final status

Phase 79H supplies:
- a bounded read-only authorization request;
- a proposed path inventory based on the consolidated Phase 79G design;
- collision and protected-path checks;
- a target-environment evidence matrix;
- a separate list of write-based capability tests;
- GO/HOLD/NO-GO decision rules;
- independent authorization gates.

**No preflight was performed. No environment probes were run. No source or test files were created or modified. No database, artifact directory, replay job, or experiment was created or executed.**

The replay persistence implementation remains NO-GO pending explicit authorization and evidence. The broader adaptive RAS research direction is unchanged.

## 14. Next phase

**Phase 79I — Read-Only Preflight Evidence Review and Implementation-Scope Reconfirmation.**

This phase should occur only after the read-only preflight has actually been authorized and completed. If approval is not granted, continue documentation-only work without representing the repository or environment as inspected.
