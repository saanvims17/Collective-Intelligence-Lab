# Blinded Evidence Packet Contract

**Status:** Proposed offline contract. This does not freeze the experiment protocol or authorize inference.

A trial's review packet is an immutable `evidence_packet.json` containing
allowlisted evidence items. Each item has exactly an `evidence_id` and
structured `content`. Items are sorted by ID, canonicalized as JSON, and
sealed with SHA-256. Reviewers cite the same packet using
`packet:sha256:<digest>` in their `evidence_refs`.

The builder rejects known unblinding keys recursively, including condition,
treatment arm, observed/controller action, oracle action, model answer, and
evaluator outcome fields. It rejects duplicate evidence IDs and non-JSON or
non-finite values. The writer uses exclusive creation and fsync; verification
checks the envelope, trial identity, canonical payload, and digest.

**Important limitation:** structural key filtering cannot identify semantic
unblinding clues in free text, timestamps, tool names, or distinctive event
patterns. A blinded custodian must select evidence using a predeclared
allowlist, remove or normalize indirect condition cues, inspect the final
rendered packet, and record release approval. The packet digest detects
content changes relative to a trusted digest; it is not a signature or proof
of source authenticity. Evidence source-byte hashes and custody-chain
verification remain a separate implementation gate.

The packet builder is a low-level primitive, not an automatic trace exporter.
Do not pass raw traces wholesale. A task-specific exporter must be specified
and audited before any reviewer receives packets.
