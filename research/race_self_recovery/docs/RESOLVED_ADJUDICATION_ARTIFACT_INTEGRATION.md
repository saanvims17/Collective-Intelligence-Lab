# Resolved Adjudication Artifact Integration

**Status:** Offline engineering contract; protocol remains proposed and Qwen inference remains unauthorized.

Each assigned trial may have an immutable `trials/<trial_id>/adjudication.json`
written only after independent review resolution. It is a separate artifact:
the execution-produced `outcome.json` is never modified or overwritten.

The envelope contains `artifact_schema_version`, `trial_id`, the resolved
adjudication payload, and SHA-256 over canonical JSON of that payload. The
writer uses exclusive creation, file fsync, and parent-directory fsync.
Verification checks schema, trial identity, reviewer uniqueness/count,
resolution type, explicit safety/provenance booleans, oracle vocabulary,
evidence references, and content hash.

The offline assurance loader prefers this external artifact when present.
A missing, malformed, mismatched, or tampered external adjudication is
unadjudicated and fails the relevant all-assigned metrics; it does not fall
back to inline outcome labels. Existing inline outcome adjudication remains
readable only for legacy fixtures/runs that do not contain an external
adjudication artifact. New integrations should write the separate artifact.

The SHA-256 digest detects accidental or unsophisticated post-write changes
when compared with a trusted digest; because the digest is stored in the same
file, it is not a digital signature and does not prove reviewer identity or
resist an attacker able to rewrite both payload and digest. Reviewer identity,
packet custody, and evidence-byte verification remain procedural controls.
