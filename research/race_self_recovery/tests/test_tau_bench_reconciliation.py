from race_recovery.tau_bench_reconciliation import (
    EnvironmentFingerprint,
    PostconditionStatus,
    StateChange,
    capture_environment_fingerprint,
    compare_environment_fingerprints,
    verify_cancel_reservation_postcondition,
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


def test_cancel_reservation_verifies_cancelled_status_and_balanced_payments():
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 250},
            {"payment_id": "card-1", "amount": -250},
            {"payment_id": "gift-2", "amount": 40},
            {"payment_id": "gift-2", "amount": -40},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="ehglp3"
    )
    assert result.tool_name == "cancel_reservation"
    assert result.status is PostconditionStatus.VERIFIED


def test_cancel_reservation_rejects_non_cancelled_status():
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "booked",
        "payment_history": [],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3"
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_unbalanced_payment_history():
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [{"payment_id": "card-1", "amount": 250}],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3"
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_wrong_reservation_id():
    reservation = {
        "reservation_id": "OTHER1",
        "status": "cancelled",
        "payment_history": [],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3"
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_returns_inconclusive_for_missing_payment_history():
    reservation = {"reservation_id": "EHGLP3", "status": "cancelled"}
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3"
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE
