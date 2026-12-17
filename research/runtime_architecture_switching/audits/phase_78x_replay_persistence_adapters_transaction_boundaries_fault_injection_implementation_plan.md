# Phase 78X — RAS Replay Persistence Adapters, Transaction Boundaries, and Fault-Injection Implementation Plan

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** Collective-Intelligence-Lab  
**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Design and implementation plan only; no source implementation, tests, replay jobs, or experiments are authorized by this document.

## 1. Purpose

Phase 78X translates the record, state-machine, idempotency, commit, and publication contracts from Phase 78W into a persistence architecture that can be implemented without assuming that metadata storage, blob/object storage, and audit/event storage share one transaction.

The central engineering problem is distributed partial failure. A worker can successfully write immutable bytes and then crash before recording metadata. A metadata commit can succeed while its acknowledgement is lost. A lease can expire while a worker is still running. A release manifest can be written while the release-key binding remains absent. The implementation must distinguish durable facts from uncertain acknowledgements and recover without duplicate logical effects or false publication.

This phase specifies:
- persistence adapter responsibilities and capability contracts;
- logical stores and source-of-truth boundaries;
- transaction and consistency boundaries;
- write/read protocols for metadata and immutable blobs;
- outbox, reconciliation, and orphan handling;
- lease and fencing persistence;
- publication commit protocol;
- fault-injection points and expected recovery;
- implementation sequencing, acceptance gates, and open decisions.

This is supporting infrastructure for reproducible offline RAS evaluation. It is not the RAS orchestrator itself and does not establish any policy's effectiveness.

## 2. Normative language and evidence boundary

The terms MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY describe intended implementation requirements. A requirement marked SHOULD requires a documented rationale if not adopted.

This document is a design artifact. Proposed interfaces and layouts are not claims that files, classes, database tables, or tests already exist. No implementation, test execution, benchmark, provider call, shadow operation, pilot, or experiment is performed in this phase.

## 3. Relationship to prior phases

- **78U** defines typed replay/dataset schemas, canonical serialization, artifact identity, versioning, and logical artifact repository interfaces.
- **78V** defines the replay pipeline, control-plane/data-plane separation, deterministic processing, at-least-once execution with idempotent effects, job recovery, and atomic publication.
- **78W** defines durable job/partition/stage/attempt/output/publication records, legal state transitions, optimistic concurrency, leases/fencing, idempotency keys, commit protocol, crash windows, and reconciliation.

Phase 78X does not redefine those contracts. Where a lower-level persistence detail needs an explicit choice, this phase records the choice as a proposal or an unresolved decision rather than silently changing a prior invariant.

## 4. Persistence design principles

1. **One authority per fact:** each durable fact has one authoritative store or binding.
2. **Immutable data, mutable pointers:** payloads and published releases are immutable; mutable state is limited to versioned metadata and compare-and-set pointers.
3. **No cross-store atomicity assumption:** correctness must not depend on a transaction spanning a database and object store unless the selected backend explicitly guarantees it.
4. **Commit by binding:** an immutable blob is not a committed logical output until an authoritative metadata binding references it.
5. **Acknowledgement is not truth:** after timeout or lost acknowledgement, read durable state by deterministic identity before retrying.
6. **Fencing at commit:** every worker-originated state-changing commit validates the current fencing token in the same atomic metadata operation that records the commit.
7. **At-least-once work, idempotent effects:** duplicate execution is expected; duplicate logical publication is prevented.
8. **Recover from evidence:** recovery derives progress from committed ledger entries and immutable artifacts, not process memory or logs alone.
9. **Consumer-visible atomicity:** consumers resolve only a committed release binding; they never discover releases by listing provisional object paths.
10. **Bounded operations:** retries, leases, queue depth, artifact size, reconciliation, and orphan retention are explicitly bounded.
11. **Auditable repair:** administrative repair is append-only, attributable, reasoned, and versioned.
12. **Provider isolation:** replay persistence does not invoke LLM/provider APIs or interact with live task execution.

## 5. Logical persistence topology

The implementation should depend on logical interfaces rather than a particular vendor or database.

### 5.1 Required logical stores

| Logical store | Authoritative for | Not authoritative for |
|---|---|---|
| Job/partition metadata store | Job state, partition state, status versions, leases, fencing generations | Artifact bytes or task execution state |
| Immutable artifact/blob store | Exact immutable payload bytes addressed by immutable identity | Whether a logical output is committed or published |
| Artifact metadata/output ledger | Logical output-key binding, content digest, provenance, stage commit | Raw source truth beyond referenced immutable inputs |
| Release registry | Release-key to verified immutable manifest binding | Mutable contents of a dataset |
| Audit/outbox store | Append-only state-change and publication intent/evidence | Replacing authoritative job or release state |
| Source manifest repository | Pinned source membership and source digests | Mutable live execution state |
| Quarantine registry/store | Quarantine status, reason, evidence references, resolution history | Silent deletion or automatic correction of source data |

These may be implemented using fewer physical services initially, provided their logical contracts and transaction boundaries remain explicit. Combining stores physically does not justify combining their semantics.

### 5.2 Control plane and data plane

The control plane owns job creation, partition planning, scheduling, leases, state transitions, retry governance, cancellation, reconciliation, validation gates, and publication authorization.

The data plane reads pinned inputs and writes attempt-scoped temporary outputs and immutable derived artifacts. It cannot independently mark a job published or bypass the output ledger.

### 5.3 Namespace separation

Use distinct namespaces or equivalent access boundaries for:
- pinned source artifacts;
- attempt-scoped temporary data;
- immutable derived artifacts;
- uncommitted candidate manifests;
- committed dataset releases;
- quarantine evidence;
- operational logs and audit records.

A temporary path must never be interpreted as a published artifact path. A release consumer must not have to infer commitment from object naming conventions.

## 6. Adapter contracts and capability discovery

### 6.1 MetadataStore

Minimum logical operations:
- `insert_if_absent(key, record)`
- `get(key)`
- `compare_and_set(key, expected_version, new_record)`
- `transact(operations)` where supported
- `scan_by_status_and_expiry(cursor, limit)` for bounded reconciliation
- `append_audit_event(event)` or write through an outbox transaction
- `health_and_capabilities()`

Required guarantees:
- atomic single-record compare-and-set or equivalent conditional update;
- durable acknowledgement semantics documented;
- unique constraints for idempotency and logical keys;
- monotonic version or fencing generation persistence;
- stable reads sufficient for reconciliation;
- bounded pagination with stable cursor semantics.

A backend that cannot provide atomic compare-and-set for lease generation and commit metadata is not suitable for the corresponding authoritative role without an explicit serialization service or stronger transaction layer.

### 6.2 ImmutableArtifactStore

Minimum logical operations:
- `put_if_absent(immutable_key, bytes, expected_digest, metadata)`
- `get(immutable_key)`
- `head(immutable_key)`
- `verify(immutable_key, expected_digest, expected_length)`
- `delete_if_unreferenced(immutable_key, gc_token)` subject to retention and reference checks

Required guarantees:
- immutable or conditional-create semantics;
- durable object identity;
- read-after-write behavior documented;
- integrity verification by digest and length;
- no silent overwrite;
- explicit error distinction for absent, inaccessible, transiently unavailable, and corrupt objects.

If the backend does not provide conditional create, use a collision-safe unique temporary upload followed by a metadata-controlled immutable binding, and document the race-resolution protocol. Never assume a normal overwrite-capable PUT is an immutable write.

### 6.3 OutputLedger

Minimum logical operations:
- `get_by_logical_key(key)`
- `bind_if_absent(key, artifact_ref, provenance, expected_fencing_token)`
- `get_by_operation_key(operation_key)`
- `list_committed_outputs(job_id, partition_id, stage_id)`
- `reconcile_pending_binding(operation_key)`

The logical output key must be unique within its declared namespace. The ledger binding is the authoritative proof that a stage output was committed. A blob existing without a ledger entry is an orphan/candidate, not a committed output.

The binding operation must atomically validate current fencing generation and insert the output ledger record, or use a transactionally equivalent serialization mechanism. Checking the token in application memory before a separate unguarded write is insufficient.

### 6.4 ReleaseRegistry

Minimum logical operations:
- `get_release_key(release_key)`
- `bind_release_if_absent(release_key, release_id, manifest_digest, expected_version)`
- `resolve_release(release_key)`
- `list_release_history(dataset_namespace, cursor, limit)`

The release registry is the only consumer-facing authority for published release resolution. An object-store manifest without a registry binding is not a published release.

### 6.5 AuditOutbox

State changes that require durable audit evidence SHOULD use a transactional outbox when the metadata store supports it. The state mutation and outbox append occur in the same metadata transaction. A dispatcher delivers outbox records at least once to the audit sink; consumers deduplicate by event ID.

If a transactional outbox is unavailable, use an explicit reconciliation-safe audit protocol and mark the weaker guarantee. Do not claim atomic state-plus-audit delivery if two independent writes are used.

### 6.6 Capability manifest

Before implementation chooses a backend, produce a versioned capability manifest covering:
- transaction scope and isolation level;
- conditional update / compare-and-set behavior;
- unique constraints;
- conditional object creation;
- read-after-write consistency;
- durability/acknowledgement contract;
- pagination stability;
- object versioning and retention lock;
- maximum object size and multipart upload semantics;
- encryption and access-control features;
- failure modes and timeout behavior.

Capability claims must come from authoritative backend documentation and/or approved local verification. This phase does not assume a specific storage vendor or claim any capability has been verified.

## 7. Transaction boundaries

### 7.1 Transaction T1 — create job and idempotency binding

Within one metadata transaction:
1. insert caller-scoped idempotency key and canonical request digest if absent;
2. create the job record in CREATED/VALIDATING state;
3. append the job-created outbox event.

If the idempotency key already exists:
- same request digest: return the existing job;
- different request digest: return IDEMPOTENCY_CONFLICT.

If the backend cannot atomically create the key and job record, use a durable request-intent record with an explicit recovery state machine. Do not permit an idempotency key to point to a missing or ambiguous job without reconciliation.

### 7.2 Transaction T2 — pin inputs and partition plan

Persist the resolved immutable source manifest reference, replay specification digest, all behavior-affecting version identities, deterministic partition plan digest, and partition records.

The partition plan is immutable after the job enters QUEUED. A changed source set, transformation, partitioning rule, or schema creates a new job/replay identity.

### 7.3 Transaction T3 — acquire or renew partition lease

Lease acquisition atomically:
- verifies partition is eligible;
- checks prior lease expiry/release condition;
- increments fencing generation;
- stores worker identity and lease expiry;
- increments partition status version;
- appends lease-acquired event through the outbox.

Renewal requires the current fencing token and lease owner. A stale token cannot renew or commit.

Clock assumptions must be documented. Lease expiry is a liveness signal, not proof that a worker stopped. Fencing, not clock precision, prevents stale writes from winning.

### 7.4 Transaction T4 — commit stage output

The blob write and metadata ledger commit are separate durability domains in the general case.

Protocol:
1. Compute canonical payload and digest.
2. Write immutable blob with conditional create.
3. Verify blob durability and digest according to adapter contract.
4. Execute a metadata transaction that checks the current partition fencing token and expected output-ledger state, inserts the logical output binding, updates stage/partition progress, and appends the stage-committed outbox event.
5. Return COMMITTED or ALREADY_COMMITTED only after reading/confirming authoritative metadata state.

If step 4 times out, do not repeat the blob write under a new logical identity. Query the output ledger by logical key/operation key. If the binding exists and matches, return idempotent success. If absent, retry the same binding transaction after validating fencing. If conflicting, quarantine.

### 7.5 Transaction T5 — checkpoint commit

A checkpoint is metadata referencing already committed outputs and persisted cursor/order/watermark state. It must not point to provisional outputs.

Persist checkpoint record and partition's committed progress in one metadata transaction where possible. If separate records are required, the checkpoint record is authoritative only after its own binding/commit marker is durable. Reconciliation must be able to reconstruct the checkpoint from committed stage ledger entries.

### 7.6 Transaction T6 — validation evidence

Validation reports are immutable artifacts. Their metadata records bind:
- job/release candidate identity;
- exact manifest candidate digest;
- validator and ruleset versions;
- coverage and exclusion accounting;
- pass/fail result and structured findings.

Validation must be invalidated if any referenced membership or manifest digest changes. Since candidate releases are immutable, a new candidate digest requires new validation evidence.

### 7.7 Transaction T7 — publish release

1. Confirm required partitions are committed.
2. Verify all artifact and provenance references.
3. Write immutable candidate manifest bytes.
4. Verify manifest bytes and referenced artifacts.
5. Persist publication intent and candidate digest.
6. Compare-and-set release key from absent to the immutable release identity/digest.
7. Persist publication receipt and job SUCCEEDED state, preferably in the same metadata transaction as the release-key binding.
8. If step 7 cannot be one transaction, the release-key binding is authoritative and the job status is reconciled from it.

A crash after release-key binding but before job status update must recover to SUCCEEDED after verification. A crash before binding leaves an unpublished candidate. A conflicting release-key digest is a hard conflict, never an overwrite.

## 8. Transactional outbox and event delivery

### 8.1 Event model

Outbox events are append-only and carry:
- event_id;
- aggregate type and ID;
- aggregate version;
- event type and schema version;
- operation/idempotency key;
- payload digest and minimal payload;
- occurred-at timestamp;
- correlation/trace ID.

Events must not contain secrets or unnecessary raw source payloads.

### 8.2 Delivery semantics

Outbox dispatch is at-least-once. Consumers deduplicate by event_id and enforce aggregate-version ordering where required. Delivery order across unrelated aggregates is not guaranteed.

Audit sink unavailability must not cause a committed job or stage transition to be rolled back. The outbox retains pending delivery and exposes lag/age metrics. If outbox capacity reaches a safety threshold, state-changing operations may be throttled or stopped according to a declared policy rather than silently dropping audit events.

### 8.3 Reconciliation

A dispatcher restart scans pending outbox records using stable cursors, delivers them, and conditionally marks them delivered. A crash after delivery but before marking delivered may cause duplicate delivery; consumers must deduplicate. A crash before delivery leaves the record pending.

## 9. Consistency model and read paths

### 9.1 Strong reads for authority decisions

Use authoritative/strongly consistent reads for:
- idempotency-key resolution;
- lease ownership and fencing generation;
- output-ledger binding;
- job/partition terminal state;
- release-key resolution;
- publication eligibility.

A stale cache must never authorize a commit or publication.

### 9.2 Eventual reads for diagnostics

Metrics dashboards, search indexes, and audit projections may be eventually consistent. They are not decision authorities. Every displayed status should identify whether it is authoritative or a projection and include the observed aggregate version where practical.

### 9.3 Read-after-write uncertainty

When a write acknowledgement is lost:
1. retain the deterministic operation key;
2. perform an authoritative lookup;
3. verify content/provenance digest and version;
4. classify as committed, absent/retryable, or conflicting/ambiguous;
5. never invent a new identity to escape uncertainty.

If the backend cannot provide a sufficiently authoritative lookup, stop the operation in an UNKNOWN/RECONCILIATION_REQUIRED state rather than report success or issue an unsafe duplicate.

## 10. Lease, fencing, and worker isolation details

- Fencing generations are monotonic per partition and durably allocated.
- Every worker attempt captures the fencing token at lease acquisition.
- Every write that changes logical stage/partition state validates the current token inside the authoritative transaction.
- Blob writes may complete after lease loss because immutable orphan bytes are harmless; ledger binding is what must be fenced.
- Lease renewal is bounded by maximum lease duration and job deadline.
- A worker must stop starting new stages when renewal fails, but may still complete local computation; its commit will be rejected if stale.
- Worker identity is diagnostic, not authority.
- A worker must not reuse a fencing token across partitions.
- Clock skew must not permit stale commits; use storage-side lease comparison or a carefully defined server-time authority.
- Concurrent duplicate attempts are permitted for recovery, but only one valid logical output binding can win.

## 11. Blob lifecycle and orphan management

### 11.1 Artifact lifecycle

Proposed states:
- TEMPORARY: attempt-scoped and not referenced by committed ledger.
- IMMUTABLE_UNBOUND: content-addressed bytes verified but not yet bound to a logical output.
- COMMITTED: referenced by a committed output-ledger entry.
- RELEASE_REFERENCED: included in a candidate or published release manifest.
- RETAINED: held for audit, retention, or legal/research requirements.
- GC_ELIGIBLE: proven unreferenced after grace period and reference scan.
- DELETED: deletion receipt retained where policy requires.

These are lifecycle classifications; content-addressed bytes themselves remain immutable.

### 11.2 Garbage-collection safety

GC must:
- use a grace period longer than maximum operation/reconciliation window;
- verify no active job, checkpoint, output ledger, candidate manifest, published release, or retention hold references the artifact;
- acquire a GC claim/token using compare-and-set;
- recheck references immediately before deletion;
- record an immutable deletion receipt;
- be idempotent and resumable.

A broad age-only deletion rule is prohibited. A failed or uncertain reference scan means retain, not delete.

### 11.3 Multipart uploads

Incomplete multipart uploads are temporary resources. Their cleanup policy must be separate from immutable committed artifact GC. A completed multipart upload must still be verified by the expected digest and bound through the output ledger.

## 12. Fault-injection model

Fault injection is a planned verification activity, not executed in Phase 78X. The implementation should expose deterministic fault points around every durable boundary.

### 12.1 Required fault points

| ID | Fault point | Expected durable state | Recovery expectation |
|---|---|---|---|
| F01 | Before job transaction | No job or key binding | Retry create request safely |
| F02 | After job transaction, before acknowledgement | Job and key binding exist | Lookup returns same job |
| F03 | During partition-plan persistence | Transaction either fully commits or does not | Resume from durable plan or recreate deterministically |
| F04 | After lease commit, before worker receives token | Lease may exist | Lease expires/reconciles; new generation fences old attempt |
| F05 | Worker pauses after lease expiry | Old worker may still compute | Stale token cannot commit |
| F06 | During temporary blob upload | Partial temporary object possible | Ignore/clean after safe retention window |
| F07 | After immutable blob write, before ledger binding | Verified unbound blob | Reuse only after identity/provenance verification |
| F08 | During output-ledger transaction | Transaction commits atomically or not | Authoritative lookup determines outcome |
| F09 | After ledger commit, before acknowledgement | Output is committed | Retry resolves to same binding |
| F10 | After ledger commit, before checkpoint update | Ledger is ahead of checkpoint | Rebuild checkpoint from committed ledger |
| F11 | Outbox dispatch after delivery, before delivered marker | Event may be delivered twice | Consumer deduplicates event ID |
| F12 | Audit sink unavailable | Outbox remains pending | Backlog visible; no event loss |
| F13 | During validation artifact write | Candidate validation incomplete | No publication eligibility |
| F14 | After candidate manifest write, before release-key binding | Candidate manifest only | Not consumer-visible; resume publication |
| F15 | After release-key binding, before job status update | Release is published | Reconciler verifies and sets job SUCCEEDED |
| F16 | Conflicting release-key binding | Existing release remains unchanged | Stop and quarantine/conflict |
| F17 | During GC after claim, before delete | Artifact remains | Recheck references and resume safely |
| F18 | During GC after delete, before receipt | Object may be absent | Reconcile absence and record deletion receipt |
| F19 | Metadata store unavailable during fencing check | No authoritative commit possible | Fail closed; do not commit |
| F20 | Object store read-after-write delay | Blob may be temporarily unreadable | Retry verification within bounded policy; no ledger commit until verified |

### 12.2 Fault-injection requirements

- Faults must be injectable at named boundaries, not through nondeterministic timing alone.
- Each test records the exact fault point, job/partition/attempt identity, pre-fault durable state, observed error, post-recovery state, and artifact digests.
- Repeated recovery must converge to the same logical state.
- Tests must verify both positive properties (valid commit eventually resolves) and negative properties (stale or conflicting commit never wins).
- Fault injection must run only against isolated test stores and synthetic fixtures.
- Never run fault injection against live task state, production storage, user data, or provider systems.

## 13. Reconciliation services and algorithms

### 13.1 Job reconciler

- Reads job and immutable partition plan.
- Reads authoritative partition states and output-ledger membership.
- Verifies terminal job state against release registry.
- Repairs only derivable status/checkpoint fields using expected-version CAS.
- Identifies missing partitions, expired leases, and impossible state combinations.
- Emits append-only reconciliation records.
- Stops and quarantines when evidence conflicts.

### 13.2 Lease reconciler

- Finds expired leases using bounded scans.
- Atomically increments fencing generation before reassigning.
- Does not assume the prior worker stopped.
- Records lease expiry, supersession, and attempt relationship.
- Prevents old worker commit through token validation.

### 13.3 Output reconciler

- Finds unbound immutable artifacts after a grace period.
- Resolves operation identity and provenance.
- Binds only when exact logical key, content digest, schema, and lineage match the expected operation and current fencing rules permit it.
- Leaves ambiguous artifacts orphaned/quarantined.
- Reconstructs progress from committed output ledger entries.

### 13.4 Publication reconciler

- Resolves deterministic release identity and candidate manifest.
- Reads release-key binding authoritatively.
- Same digest binding means published; absent binding means candidate only; different digest means conflict.
- Reconciles job terminal status from verified release state.
- Never moves or overwrites a published manifest.

### 13.5 Outbox reconciler

- Delivers pending events at least once.
- Deduplicates by event ID at consumers.
- Records delivery attempts and lag.
- Does not delete pending events until durable delivery acknowledgement is recorded.

## 14. Operational observability and resource limits

Required metrics:
- job/partition counts by state and age;
- lease acquisition, renewal, expiry, and fencing rejection counts;
- stage attempts, retries, and retry exhaustion;
- immutable bytes written, verified, unbound, and orphaned;
- output-ledger commit latency and conflict counts;
- transaction conflicts and uncertain acknowledgements;
- outbox backlog, oldest pending age, duplicate deliveries;
- reconciliation actions, duration, and unresolved cases;
- publication candidates, successful bindings, conflicts, and validation failures;
- GC scan completeness, retained objects, deleted objects, and skipped ambiguous references.

Resource limits:
- max concurrent jobs and partitions;
- bounded queue depth;
- max event and artifact size;
- max temporary storage per job;
- max retry attempts and elapsed retry window;
- max reconciliation batch size and wall time;
- max orphan retention and storage quota;
- max outbox backlog before throttling;
- per-job and global CPU/memory/disk budgets.

Resource exhaustion must produce backpressure or typed failure, not partial silent data loss.

## 15. Security, privacy, and operational governance

- Use least privilege for each adapter and namespace.
- Separate worker write permission from release-publication permission.
- Workers may write attempt-scoped blobs but cannot bind a release key.
- Only the coordinator/publication authority may commit release bindings.
- GC identity must be separate and restricted to eligible artifacts.
- Encrypt sensitive source and derived artifacts at rest and in transit where supported.
- Redact secrets and sensitive payload fields from logs, error records, and audit events.
- Keep source data references and access logs under explicit retention rules.
- Record operator actions, repair decisions, schema migrations, and policy exceptions.
- Test stores and synthetic fault-injection fixtures must be isolated from live or production data.

## 16. Proposed additive implementation layout

Subject to repository audit before coding:

```text
src/ras_replay/
  persistence/
    capabilities.py
    metadata_store.py
    immutable_artifact_store.py
    output_ledger.py
    release_registry.py
    audit_outbox.py
    adapters/
      # backend-specific adapters added only after capability review
  transactions/
    job_creation.py
    partition_lease.py
    stage_commit.py
    checkpoint_commit.py
    release_publication.py
  recovery/
    job_reconciler.py
    lease_reconciler.py
    output_reconciler.py
    publication_reconciler.py
    outbox_dispatcher.py
    orphan_gc.py
  observability/
    metrics.py
    audit.py
  testing/
    fault_points.py
    fake_metadata_store.py
    fake_artifact_store.py
    crash_harness.py

tests/ras_replay/
  persistence/
  transactions/
  recovery/
  fault_injection/
```

This is a proposed additive layout only. Do not create these files until implementation is explicitly approved and the repository is audited. Preserve existing untracked files and unrelated research.

## 17. Implementation sequence after approval

### Step 0 — Repository and backend capability audit
- Inspect current storage abstractions, SQLite usage, experiment ledger, file/artifact conventions, dependency policy, and test fixtures.
- Determine whether existing components can be reused without changing protected modules.
- Produce a capability matrix for candidate metadata and artifact stores.
- Confirm transaction isolation, conditional writes, durability, and consistency semantics.
- Do not select a production backend from assumption alone.

### Step 1 — Persistence contracts and conformance fakes
- Define typed adapter protocols and capability manifest.
- Implement deterministic in-memory/fake adapters for contract tests.
- Validate expected error categories and CAS behavior.

### Step 2 — Metadata transactions and outbox
- Implement job creation/idempotency binding.
- Implement versioned state updates and partition leases.
- Implement fencing and transactional outbox or documented fallback.

### Step 3 — Immutable artifacts and output ledger
- Implement conditional artifact writes and verification.
- Implement logical output binding with fencing validation.
- Implement uncertain-acknowledgement resolution.

### Step 4 — Checkpoints and reconciliation
- Implement checkpoint references to committed outputs.
- Implement job, lease, output, and outbox reconciliation.
- Demonstrate recovery from every relevant durable boundary.

### Step 5 — Publication registry
- Implement candidate manifest validation.
- Implement release-key compare-and-set.
- Implement publication reconciliation and consumer resolution.

### Step 6 — Fault-injection conformance
- Run the approved fault matrix on isolated synthetic fixtures.
- Verify safety invariants, convergence, idempotency, and bounded recovery.
- Record results in immutable test reports.

### Step 7 — Integrate replay pipeline
- Connect the existing planned replay components through the adapters.
- Validate deterministic outputs, lineage, leakage checks, and release membership.
- Only after these gates should offline policy replay be considered.

## 18. Planned acceptance gates

**Gate A — Backend capability verified**
- Every selected adapter has a capability manifest.
- Required CAS/conditional-write/durability guarantees are documented.
- No correctness-critical assumption remains implicit.

**Gate B — Transaction boundaries proven**
- Job idempotency binding cannot diverge from job creation.
- Lease generation and fencing are atomic.
- Stage commit checks fencing at authoritative commit.
- Publication binding is atomic and immutable.

**Gate C — Uncertain acknowledgement recovery**
- Every write boundary can be resolved by deterministic identity.
- The system never reports success from a timeout alone.
- Repeated retries do not create conflicting logical effects.

**Gate D — Fault-injection conformance**
- Required fault points have deterministic tests.
- Recovery converges to valid terminal states.
- Stale workers and conflicting writes cannot win.

**Gate E — Publication and consumer safety**
- Unpublished candidates are not discoverable as releases.
- Only verified release-key bindings are consumer-visible.
- Published releases remain immutable.

**Gate F — Operational and governance safety**
- Retries, leases, queues, storage, reconciliation, and GC are bounded.
- Audit events are recoverable.
- Privacy, access, retention, and repository boundaries are respected.

**Gate G — Replay integration readiness**
- Deterministic replay and dataset integrity checks pass on approved synthetic fixtures.
- No live provider or task-execution side effects occur.
- Evidence classes remain separate.

These are future acceptance criteria; none are claimed as passed.

## 19. Planned fault-injection test matrix — not executed

Minimum tests:
- Job creation crash before/after idempotency transaction.
- Duplicate create with same and conflicting request digest.
- Partition-plan transaction interruption.
- Lease acquisition acknowledgement loss.
- Lease expiry while old worker remains active.
- Stale fencing token on output commit.
- Metadata-store outage during commit.
- Blob write interruption and multipart cleanup.
- Blob durable but ledger absent.
- Ledger committed but acknowledgement lost.
- Checkpoint lag behind output ledger.
- Outbox duplicate delivery and prolonged sink outage.
- Candidate manifest written but release binding absent.
- Release binding committed but job status stale.
- Conflicting release-key compare-and-set.
- Object store read-after-write delay.
- Orphan GC racing with delayed reconciliation.
- Metadata pagination interruption and resume.
- Reconciler repeated execution and idempotent convergence.
- Access revocation during a job.
- Secret redaction in every failure path.

No tests are executed in this phase.

## 20. Risks and unresolved decisions

1. **Backend choice:** The repository has existing SQLite-backed persistence in other areas, but this does not prove SQLite is the correct or sufficient backend for every replay artifact and concurrency workload. Audit actual requirements before selection.
2. **Object-store guarantees:** Conditional create, read-after-write, multipart completion, and retention semantics vary by backend and must be verified.
3. **Transaction scope:** If metadata transactions cannot atomically update output ledger, partition progress, and outbox, define one authoritative commit record and reconstruct derived progress from it.
4. **Clock and lease semantics:** Avoid depending on worker clocks for fencing. Define authoritative time source and bounded lease behavior.
5. **Outbox fallback:** If no transactional outbox is feasible, explicitly document the audit gap and reconciliation protocol; do not overstate guarantees.
6. **GC races:** Orphan cleanup is safety-critical and must remain conservative under uncertainty.
7. **Deterministic artifact bytes:** Hash equality depends on canonical serialization and deterministic transformations, not just stable file paths.
8. **Large artifacts:** Multipart upload and digest verification may require streaming and chunk-level integrity metadata.
9. **Schema evolution:** Adapter record schema changes must be versioned and compatible with immutable historical releases.
10. **Operational complexity:** Avoid introducing distributed services or a queue broker unless measured requirements justify them. A modular initial deployment can preserve the contracts without premature infrastructure complexity.

## 21. Protected boundaries and authorization

This phase authorizes documentation only. It does not authorize source-code changes, test execution, replay jobs, provider calls, shadow operation, pilots, or experiments.

The primary research remains adaptive Runtime Architecture Switching. Replay persistence is enabling infrastructure for offline evaluation and is not the central research contribution.

Preserve:
- existing OpenAI-specific executor and aggregator;
- frozen OpenAI pilot configuration;
- existing C1 executor and fixed `FourConditionRunner`;
- provider-agnostic interfaces;
- checkpoint and budget implementations;
- existing untracked files and unrelated research.

Any future implementation must be additive, follow a repository audit, and receive explicit approval. Do not alter the fixed C1/C2 causal study or merge its evidence with the primary adaptive RAS policy evaluation.

## 22. Completion definition and next phase

Phase 78X is complete as a design specification when:
- adapter contracts and capability manifest are defined;
- logical source-of-truth boundaries are explicit;
- transaction boundaries and uncertain-acknowledgement protocols are specified;
- fencing, outbox, artifact lifecycle, publication, and GC semantics are coherent;
- fault-injection points and expected recovery states are enumerated;
- implementation order and acceptance gates are documented;
- protected boundaries and authorization limits are explicit.

**Recommended next phase: Phase 78Y — Replay Persistence Reference Architecture, Backend Selection Matrix, and Repository Integration Readiness Audit.**

Phase 78Y should compare candidate persistence implementations against the capability manifest and inspect the actual repository foundations before any implementation decision. It must not select a backend or claim readiness without evidence.

After replay infrastructure is implemented and validated, the next central RAS research work should formalize runtime deterioration and switching-opportunity detection: distinguish evidence that the current architecture is struggling from evidence that a specific alternative is likely to improve task outcomes enough to justify switching cost and risk.
