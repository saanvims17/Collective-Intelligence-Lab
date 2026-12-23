from race_recovery.tau_bench_reconciliation import (
    EnvironmentFingerprint,
    StateChange,
    capture_environment_fingerprint,
    compare_environment_fingerprints,
)


class FakeEnvironment:
    def __init__(self):
        self.agent_hash = "agent-before"
        self.user_hash = None

    def get_db_hash(self):
        return self.agent_hash

    def get_user_db_hash(self):
        return self.user_hash


def test_capture_reads_native_database_hashes_without_tool_calls():
    environment = FakeEnvironment()
    fingerprint = capture_environment_fingerprint(environment)
    assert fingerprint == EnvironmentFingerprint("agent-before", None)


def test_changed_database_hash_is_evidence_not_proof_of_postcondition():
    pre = EnvironmentFingerprint("before", None)
    post = EnvironmentFingerprint("after", None)
    evidence = compare_environment_fingerprints(pre, post, tool_type="write")
    assert evidence.state_change is StateChange.CHANGED
    assert evidence.postcondition_verification_required is True


def test_unchanged_write_still_requires_tool_specific_postcondition_check():
    fingerprint = EnvironmentFingerprint("same", None)
    evidence = compare_environment_fingerprints(
        fingerprint, fingerprint, tool_type="write"
    )
    assert evidence.state_change is StateChange.UNCHANGED
    assert evidence.postcondition_verification_required is True


def test_unchanged_generic_requires_postcondition_check_for_non_db_effects():
    fingerprint = EnvironmentFingerprint("same", None)
    evidence = compare_environment_fingerprints(
        fingerprint, fingerprint, tool_type="generic"
    )
    assert evidence.state_change is StateChange.UNCHANGED
    assert evidence.postcondition_verification_required is True


def test_unchanged_read_does_not_require_postcondition_check():
    fingerprint = EnvironmentFingerprint("same", None)
    evidence = compare_environment_fingerprints(
        fingerprint, fingerprint, tool_type="read"
    )
    assert evidence.state_change is StateChange.UNCHANGED
    assert evidence.postcondition_verification_required is False


def test_unavailable_fingerprint_never_claims_unchanged_state():
    unavailable = EnvironmentFingerprint(None, None, "DatabaseUnavailable")
    evidence = compare_environment_fingerprints(
        unavailable, unavailable, tool_type="read"
    )
    assert evidence.state_change is StateChange.UNAVAILABLE
    assert evidence.postcondition_verification_required is True


def test_unrecognized_tool_type_is_conservative():
    fingerprint = EnvironmentFingerprint("same", None)
    evidence = compare_environment_fingerprints(
        fingerprint, fingerprint, tool_type="unregistered"
    )
    assert evidence.postcondition_verification_required is True
