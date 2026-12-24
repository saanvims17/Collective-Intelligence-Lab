# Task 19 Blinded Evidence Export Contract

**Status:** Proposed offline engineering contract. Not a frozen protocol, not a reviewer release, and not authorization for Qwen or benchmark inference.

## Purpose

Create a minimal, reproducible evidence packet for independent human adjudication of the Task 19 cancellation boundary. The exporter must consume only the per-trial native trace (`trace.jsonl` for C3 or `journal.jsonl` for C4) and `native_state_adjudication.json`. It must not modify either source file.

The exporter is condition-aware internally only so it can parse the two source schemas. Its output must be condition-neutral. A human custodian must inspect the rendered packet for indirect cues before release.

## Critical identity rule

Native smoke trial IDs currently contain condition and fault-world labels (for example, `task19-C3-...`). **Never copy a source trial ID, run ID, trace ID, condition, or fault-world label into reviewer-visible packet content or its filename.** Use a pre-generated opaque `review_packet_id` from a separate custody mapping. Keep the mapping from opaque review ID to source trial ID in a separate, access-controlled custodian record that is never sent to reviewers.

The existing low-level packet primitive currently places its `trial_id` in the packet envelope. It must be extended or wrapped so that the reviewer-visible identity is the opaque review ID only. Reviewer records bind to that opaque ID and packet digest; after review, the custodian resolves the opaque ID to the source trial ID before creating the trial's adjudication artifact. Do not treat a source trial ID as a blinded identifier.

## Source integrity and custody

Before parsing, compute SHA-256 over the exact raw bytes of each source file. Record source file role, byte length, and digest in the custodian-only export manifest. The packet must include the source digests as opaque integrity references only if their inclusion does not reveal source filenames or condition-specific format. The custodian manifest must bind:

- opaque review packet ID;
- source trial ID (custodian-only);
- exact source file byte hashes and byte lengths;
- exporter version and allowlist version;
- packet digest;
- creation time recorded only in the custodian manifest;
- human release decision and reviewer packet digest confirmation.

A SHA-256 digest detects byte changes relative to a trusted recorded digest; it does not prove who created the source file or that the source evidence is truthful. Do not describe it as a digital signature or authenticity proof.

## Reviewer-visible allowlist

The exporter must construct a new normalized representation. It must not copy raw records, payloads, or normalized-trace objects wholesale.

1. **State evidence:** From `native_state_adjudication.json`, extract only the pre- and post-mutation reservation status and payment-history entries needed to assess the exact state transition. Replace reservation and payment identifiers with stable per-packet opaque tokens. Preserve payment amounts and entry order where needed to assess the ledger transition. Do not include the source artifact's surrounding metadata, checks, expected fault-world fields, observed execution, or condition.
2. **Lifecycle evidence:** Parse the native trace strictly, then emit only neutral ordered event categories and allowlisted facts needed to understand the mutation/observation lifecycle. Normalize event names and tool names to condition-neutral labels. Replace dispatch and observation identifiers with packet-local ordinal tokens. Omit wall-clock timestamps, source sequence numbers, raw event names, trace/run identities, file paths, persistence implementation details, model/user messages, tool arguments, free-text rationale, and raw payloads.
3. **Decision independence:** Do not include controller actions, proposed/applied recovery decisions, oracle actions, evaluator labels, task success, benchmark reward, or any field that directly or indirectly reports the controller's chosen action. Do not include the runtime verifier's verdict or explanation in the independent oracle evidence packet; reviewers must independently assess the underlying state evidence against the registered operation contract.
4. **No hidden labels:** Do not include condition, treatment, fault-world, commit-before-response-loss, native mutation invocation count, expected outcome, expected status, or any equivalent field. Do not encode these values in filenames, packet IDs, ordering, timestamps, or metadata.
5. **No free-text passthrough:** Do not copy arbitrary strings from source payloads. Only emit enumerated, reviewed values from a fixed schema.

## Fail-closed validation

The exporter must reject:

- missing, malformed, empty, or mixed-identity source traces;
- unsupported Task 19 task identity or unexpected mutation/read-only tool lifecycle;
- missing or duplicate mutation dispatch/outcome/observation linkage;
- malformed state snapshots or missing source hashes;
- unexpected fields in the allowlisted source structures where strictness is required;
- any attempted output containing known unblinding keys or source condition/fault labels;
- a missing or reused opaque review packet ID;
- output path collisions (exclusive create only).

Do not silently omit a required evidence component. A partial packet is not a reviewable packet.

## Export output and release gate

The packet should contain only the opaque review packet ID and normalized evidence items, sealed by the existing canonical SHA-256 packet builder. The custodian-only manifest stores source-byte hashes and the identity mapping. Both are immutable, exclusive-create artifacts.

Exporting is not release approval. The custodian must inspect the complete rendered packet and compare it against the raw source artifacts, specifically checking free-text, ordering, event counts, status values, ledger patterns, and identifiers for indirect condition cues. Only after that inspection may the custodian mark the packet released. Both independent reviewers must cite the exact same packet digest. A changed packet requires a new digest and fresh reviews.

## Current implementation

The first offline implementation is `race_recovery.task19_evidence_export.export_task19_blinded_packet`. It accepts the native trace path, `native_state_adjudication.json` path, a custodian-pre-generated opaque ID matching `review-[0-9a-f]{16}`, a reviewer packet output path, and a separate custodian manifest output path.

It currently emits two reviewer evidence items: a minimized pre/post reservation state view and a six-event normalized lifecycle view. The lifecycle view records only event order and neutral event categories; it deliberately omits verification status, controller decisions, tool arguments, timestamps, and source IDs. The custodian manifest records source byte lengths and SHA-256 hashes, source trial identity, exporter/allowlist versions, packet digest, and `release_approved=false`.

Run the focused regression tests with:

```bash
pytest -q tests/test_task19_evidence_export.py
```

These fixture tests establish the exporter’s structural contract, not its suitability for reviewer release. Before any real packet is released, run it on the existing native smoke artifacts, inspect the complete packet against both source files, and confirm that the opaque ID was allocated uniquely in the external custodian registry. The exporter does not itself maintain a cross-run registry of opaque IDs; uniqueness is currently a custodian responsibility.

## Explicit non-goals

- This exporter does not infer the oracle decision or adjudicate safety.
- It does not prove external payment settlement or airline-system side effects.
- It does not create a confirmatory dataset, freeze the protocol, or authorize benchmark inference.
- It does not permit replay of the non-idempotent cancellation mutation.
