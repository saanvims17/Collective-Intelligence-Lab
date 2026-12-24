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


def test_cancel_reservation_verifies_exact_single_transition_from_baseline():
    baseline = {
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [
            {"payment_id": "card-1", "amount": 250},
            {"payment_id": "gift-2", "amount": 40},
        ],
    }
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 250},
            {"payment_id": "gift-2", "amount": 40},
            {"payment_id": "card-1", "amount": -250},
            {"payment_id": "gift-2", "amount": -40},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="ehglp3",
        pre_mutation_reservation=baseline,
    )
    assert result.tool_name == "cancel_reservation"
    assert result.status is PostconditionStatus.VERIFIED


def test_cancel_reservation_treats_explicit_null_status_as_not_verified():
    # The pinned τ-bench Reservation model defines status as Optional and
    # defaults it to None, so a present null means "not cancelled".
    reservation = {
        "reservation_id": "Z7GOZK",
        "status": None,
        "payment_history": [{"payment_id": "gift-1", "amount": 169}],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="Z7GOZK",
        pre_mutation_reservation={
            "reservation_id": "Z7GOZK", "status": None,
            "payment_history": [{"payment_id": "gift-1", "amount": 169}],
        },
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_treats_omitted_status_as_inconclusive():
    reservation = {
        "reservation_id": "Z7GOZK",
        "payment_history": [{"payment_id": "gift-1", "amount": 169}],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="Z7GOZK",
        pre_mutation_reservation={
            "reservation_id": "Z7GOZK", "status": None,
            "payment_history": [{"payment_id": "gift-1", "amount": 169}],
        },
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE


def test_cancel_reservation_rejects_non_cancelled_status():
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "booked",
        "payment_history": [],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3", "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 250}],
        },
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_unbalanced_payment_history():
    reservation = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [{"payment_id": "card-1", "amount": 250}],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3", "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 250}],
        },
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_wrong_reservation_id():
    reservation = {
        "reservation_id": "OTHER1",
        "status": "cancelled",
        "payment_history": [],
    }
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3", "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 125}],
        },
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_returns_inconclusive_for_missing_payment_history():
    reservation = {"reservation_id": "EHGLP3", "status": "cancelled"}
    result = verify_cancel_reservation_postcondition(
        reservation, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3", "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 125}],
        },
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE



def test_cancel_reservation_fails_closed_without_pre_mutation_baseline():
    current = {
        "reservation_id": "EHGLP3", "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        current, expected_reservation_id="EHGLP3"
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE


def test_cancel_reservation_rejects_replayed_mutation_even_when_ledger_balances():
    baseline = {
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    }
    replayed = {
        "reservation_id": "EHGLP3", "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
            {"payment_id": "card-1", "amount": -125},
            {"payment_id": "card-1", "amount": 125},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        replayed, expected_reservation_id="EHGLP3",
        pre_mutation_reservation=baseline,
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_baseline_without_status_as_inconclusive():
    current = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        current, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3",
            "payment_history": [{"payment_id": "card-1", "amount": 125}],
        },
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE


def test_cancel_reservation_rejects_already_cancelled_baseline():
    current = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        current, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3",
            "status": "cancelled",
            "payment_history": [{"payment_id": "card-1", "amount": 125}],
        },
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


def test_cancel_reservation_rejects_non_positive_baseline_payment():
    current = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 0},
            {"payment_id": "card-1", "amount": 0},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        current, expected_reservation_id="EHGLP3",
        pre_mutation_reservation={
            "reservation_id": "EHGLP3",
            "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 0}],
        },
    )
    assert result.status is PostconditionStatus.INCONCLUSIVE


def test_cancel_reservation_rejects_concurrent_payment_history_change():
    baseline = {
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    }
    concurrently_changed = {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
            {"payment_id": "card-2", "amount": 10},
        ],
    }
    result = verify_cancel_reservation_postcondition(
        concurrently_changed, expected_reservation_id="EHGLP3",
        pre_mutation_reservation=baseline,
    )
    assert result.status is PostconditionStatus.NOT_VERIFIED


class FakeJournal:
    def __init__(self):
        self.records = []

    def append(self, event_type, payload):
        self.records.append((event_type, payload))


class FakeReservationEnvironment:
    def __init__(self, reservation, *, tool_type="read", mutates_state=False, error=None):
        self.reservation = reservation
        self.error = error
        self.calls = []
        self.agent_hash = "agent-state"
        self.user_hash = None
        self.tools = type("Tools", (), {
            "tool_type": lambda _self, name: tool_type,
            "tool_mutates_state": lambda _self, name: mutates_state,
        })()

    def get_db_hash(self):
        return self.agent_hash

    def get_user_db_hash(self):
        return self.user_hash

    def use_tool(self, name, **kwargs):
        self.calls.append((name, kwargs))
        if self.error:
            raise self.error
        assert name == "get_reservation_details"
        return self.reservation


def _cancelled_reservation():
    return {
        "reservation_id": "EHGLP3",
        "status": "cancelled",
        "payment_history": [
            {"payment_id": "card-1", "amount": 125},
            {"payment_id": "card-1", "amount": -125},
        ],
    }


def test_real_execution_journal_accepts_rejected_baseline_lifecycle(tmp_path):
    from race_recovery.journal import ExecutionJournal, analyze_journal
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    class NoFingerprintEnvironment(FakeReservationEnvironment):
        def get_db_hash(self):
            return None

    path = tmp_path / "rejected-baseline.journal.jsonl"
    environment = NoFingerprintEnvironment({
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    with ExecutionJournal(
        path, run_id="run-rejected-baseline", task_id="task-rejected-baseline",
        replicate=0,
    ) as journal:
        observer = TauBenchReconciliationObserver(
            environment=environment, journal=journal,
            tool_budget=BenchmarkToolBudget(max_calls=2),
        )
        try:
            observer.capture_cancel_reservation_baseline(
                reservation_id="EHGLP3", dispatch_id="mutation-dispatch-rejected"
            )
        except RuntimeError as exc:
            assert "fingerprints are unavailable or inconsistent" in str(exc)
        else:
            raise AssertionError("Unsafe baseline must be rejected")

    summary = analyze_journal(path)
    assert summary["record_count"] == 3
    assert summary["dispatch_count"] == 0
    assert summary["unresolved_dispatches"] == []
    assert summary["task_interrupted"] is True


def test_real_execution_journal_accepts_complete_reconciliation_lifecycle(tmp_path):
    from race_recovery.journal import ExecutionJournal, analyze_journal
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    path = tmp_path / "reconciliation.journal.jsonl"
    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    budget = BenchmarkToolBudget(max_calls=3)

    with ExecutionJournal(
        path, run_id="run-reconciliation", task_id="task-reconciliation", replicate=0
    ) as journal:
        observer = TauBenchReconciliationObserver(
            environment=environment, journal=journal, tool_budget=budget
        )
        baseline = observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="mutation-dispatch-1"
        )
        budget.reserve_call(tool_name="cancel_reservation", call_kind="agent")
        environment.reservation = _cancelled_reservation()
        observer.verify_cancel_reservation(
            reservation_id="EHGLP3",
            pre_mutation_reservation=baseline.snapshot,
            pre_mutation_observation_sha256=baseline.observation_sha256,
            pre_mutation_observation_id=baseline.observation_id,
            pre_mutation_dispatch_id=baseline.dispatch_id,
            dispatch_id="mutation-dispatch-1",
        )

    summary = analyze_journal(path)
    assert summary["record_count"] == 6
    assert summary["dispatch_count"] == 0
    assert summary["unresolved_dispatches"] == []
    assert summary["task_interrupted"] is True


def test_reconciliation_observer_journals_read_and_verification_with_shared_budget():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    baseline_reservation = {
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    }
    environment = FakeReservationEnvironment(baseline_reservation)
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=3)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="dispatch-observer-test"
    )
    budget.reserve_call(tool_name="cancel_reservation", call_kind="agent")
    environment.reservation = _cancelled_reservation()

    result = observer.verify_cancel_reservation(
        reservation_id="EHGLP3",
        pre_mutation_reservation=baseline.snapshot,
        pre_mutation_observation_sha256=baseline.observation_sha256,
        pre_mutation_observation_id=baseline.observation_id,
        pre_mutation_dispatch_id=baseline.dispatch_id,
        dispatch_id="dispatch-observer-test",
    )

    assert result.verification.status is PostconditionStatus.VERIFIED
    assert result.observation_sha256
    assert result.tool_call_number == 3
    assert len(environment.calls) == 2
    assert budget.snapshot() == {
        "max_calls": 3, "dispatched_calls": 3, "remaining_calls": 0
    }
    assert [event for event, _ in journal.records] == [
        "cancellation_baseline_dispatching",
        "cancellation_baseline_received",
        "reconciliation_observation_dispatching",
        "reconciliation_observation_received",
        "reconciliation_postcondition_verified",
    ]
    assert journal.records[0][1]["dispatch_id"] == "dispatch-observer-test"
    assert journal.records[2][1]["dispatch_id"] == "dispatch-observer-test"
    assert journal.records[3][1]["observation_sha256"] == result.observation_sha256
    assert journal.records[4][1]["status"] == "verified"
    assert "EHGLP3" not in repr(journal.records)


def test_baseline_capture_fails_closed_when_fingerprints_are_unavailable():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    class NoFingerprintEnvironment(FakeReservationEnvironment):
        def get_db_hash(self):
            return None

    environment = NoFingerprintEnvironment({
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=2),
    )

    try:
        observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="dispatch-no-baseline-hash"
        )
    except RuntimeError as exc:
        assert "fingerprints are unavailable or inconsistent" in str(exc)
    else:
        raise AssertionError("Baseline without comparable fingerprints must be rejected")

    assert len(environment.calls) == 1
    assert [event for event, _ in journal.records] == [
        "cancellation_baseline_dispatching", "cancellation_baseline_rejected",
    ]
    assert journal.records[-1][1]["reason"] == "baseline_read_only_fingerprint_unavailable"


def test_baseline_capture_fails_closed_when_read_changes_environment_state():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    class MutatingReadEnvironment(FakeReservationEnvironment):
        def use_tool(self, name, **kwargs):
            result = super().use_tool(name, **kwargs)
            self.agent_hash = "changed-during-read"
            return result

    environment = MutatingReadEnvironment({
        "reservation_id": "EHGLP3", "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=2),
    )

    try:
        observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="dispatch-mutating-baseline"
        )
    except RuntimeError as exc:
        assert "changed the environment state" in str(exc)
    else:
        raise AssertionError("Baseline read that changes state must be rejected")

    assert len(environment.calls) == 1
    assert [event for event, _ in journal.records] == [
        "cancellation_baseline_dispatching", "cancellation_baseline_rejected",
    ]
    assert journal.records[-1][1]["reason"] == "baseline_read_only_state_changed"


def test_cancellation_baseline_is_detached_and_bound_to_dispatch():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    live_reservation = {
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    }
    environment = FakeReservationEnvironment(live_reservation)
    journal = FakeJournal()
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )

    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="dispatch-123"
    )
    live_reservation["status"] = "cancelled"
    live_reservation["payment_history"].append(
        {"payment_id": "card-1", "amount": -125}
    )

    assert baseline.snapshot["status"] is None
    assert len(baseline.snapshot["payment_history"]) == 1
    assert baseline.observation_sha256
    assert journal.records[0][0] == "cancellation_baseline_dispatching"
    assert journal.records[0][1]["dispatch_id"] == "dispatch-123"
    assert journal.records[1][0] == "cancellation_baseline_received"
    assert journal.records[1][1]["dispatch_id"] == "dispatch-123"



def test_reconciliation_rejects_mutated_baseline_snapshot_before_read():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=3)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="dispatch-integrity"
    )
    baseline.snapshot["payment_history"].append(
        {"payment_id": "card-1", "amount": -125}
    )

    try:
        observer.verify_cancel_reservation(
            reservation_id="EHGLP3",
            pre_mutation_reservation=baseline.snapshot,
            pre_mutation_observation_sha256=baseline.observation_sha256,
            pre_mutation_observation_id=baseline.observation_id,
            pre_mutation_dispatch_id=baseline.dispatch_id,
            dispatch_id="dispatch-integrity",
        )
    except ValueError as exc:
        assert "no longer matches its captured observation digest" in str(exc)
    else:
        raise AssertionError("Mutated baseline evidence must be rejected")

    assert len(environment.calls) == 1  # baseline only; no post-outcome read
    assert budget.dispatched_calls == 1
    assert journal.records[-1][0] == "reconciliation_baseline_integrity_rejected"

def test_baseline_capture_rejects_already_cancelled_reservation():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=3)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="dispatch-already-cancelled"
        )
    except RuntimeError as exc:
        assert "does not prove an unmodified reservation" in str(exc)
    else:
        raise AssertionError("Expected an already-cancelled baseline to be rejected")

    assert len(environment.calls) == 1
    assert journal.records[-1][0] == "cancellation_baseline_rejected"
    assert budget.dispatched_calls == 1


def test_baseline_capture_blocks_when_read_only_semantics_are_not_confirmed():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment(
        {
            "reservation_id": "EHGLP3",
            "status": None,
            "payment_history": [{"payment_id": "card-1", "amount": 125}],
        },
        tool_type="generic",
    )
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=3)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="dispatch-untrusted-observer"
        )
    except RuntimeError as exc:
        assert "not confirmed READ-only" in str(exc)
    else:
        raise AssertionError("Expected baseline capture to be blocked")

    assert environment.calls == []
    assert budget.dispatched_calls == 0
    assert journal.records == []


def test_baseline_capture_budget_exhaustion_blocks_before_read():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, BenchmarkToolBudgetError,
        TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=1)
    budget.reserve_call(tool_name="prior_tool", call_kind="agent")
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.capture_cancel_reservation_baseline(
            reservation_id="EHGLP3", dispatch_id="dispatch-no-budget"
        )
    except BenchmarkToolBudgetError:
        pass
    else:
        raise AssertionError("Expected baseline capture to be blocked by budget")

    assert environment.calls == []
    assert budget.dispatched_calls == 1
    assert journal.records == []


def test_reconciliation_rejects_baseline_without_dispatch_identity_before_read():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=3)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.verify_cancel_reservation(
            reservation_id="EHGLP3",
            pre_mutation_reservation={
                "reservation_id": "EHGLP3",
                "status": None,
                "payment_history": [{"payment_id": "card-1", "amount": 125}],
            },
        )
    except ValueError as exc:
        assert "requires a non-empty dispatch_id" in str(exc)
    else:
        raise AssertionError("An unbound baseline must not be accepted")

    assert environment.calls == []
    assert budget.dispatched_calls == 0
    assert journal.records == []



def test_budget_block_does_not_consume_baseline_observation():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, BenchmarkToolBudgetError,
        PostconditionStatus, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="mutation-dispatch-budget"
    )
    budget.reserve_call(tool_name="cancel_reservation", call_kind="agent")

    kwargs = {
        "reservation_id": "EHGLP3",
        "pre_mutation_reservation": baseline.snapshot,
        "pre_mutation_observation_sha256": baseline.observation_sha256,
        "pre_mutation_observation_id": baseline.observation_id,
        "pre_mutation_dispatch_id": baseline.dispatch_id,
        "dispatch_id": baseline.dispatch_id,
    }
    try:
        observer.verify_cancel_reservation(**kwargs)
    except BenchmarkToolBudgetError:
        pass
    else:
        raise AssertionError("Expected exhausted budget to block reconciliation")

    assert len(environment.calls) == 1
    assert baseline.observation_id not in observer._consumed_baseline_observation_ids

    budget.max_calls = 3
    result = observer.verify_cancel_reservation(**kwargs)
    assert result.verification.status in {
        PostconditionStatus.VERIFIED,
        PostconditionStatus.NOT_VERIFIED,
        PostconditionStatus.INCONCLUSIVE,
    }
    assert len(environment.calls) == 2
    assert baseline.observation_id in observer._consumed_baseline_observation_ids


def test_reconciliation_rejects_mutated_stale_baseline_before_read():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=4)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="mutation-dispatch-stale"
    )
    stale_copy = baseline.snapshot
    stale_copy["payment_history"].append(
        {"payment_id": "tampered", "amount": -125}
    )

    try:
        observer.verify_cancel_reservation(
            reservation_id="EHGLP3",
            pre_mutation_reservation=stale_copy,
            pre_mutation_observation_sha256=baseline.observation_sha256,
            pre_mutation_observation_id=baseline.observation_id,
            pre_mutation_dispatch_id=baseline.dispatch_id,
            dispatch_id=baseline.dispatch_id,
        )
    except ValueError as exc:
        assert "captured observation digest" in str(exc)
    else:
        raise AssertionError("Mutated baseline evidence must be rejected")

    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1
    assert baseline.observation_id not in observer._consumed_baseline_observation_ids
    assert journal.records[-1][0] == "reconciliation_baseline_integrity_rejected"


def test_reconciliation_rejects_reuse_of_same_baseline_observation():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=5)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="mutation-dispatch-A"
    )
    kwargs = {
        "reservation_id": "EHGLP3",
        "pre_mutation_reservation": baseline.snapshot,
        "pre_mutation_observation_sha256": baseline.observation_sha256,
        "pre_mutation_observation_id": baseline.observation_id,
        "pre_mutation_dispatch_id": baseline.dispatch_id,
        "dispatch_id": baseline.dispatch_id,
    }
    observer.verify_cancel_reservation(**kwargs)
    calls_after_first_verification = len(environment.calls)
    budget_after_first_verification = budget.dispatched_calls

    try:
        observer.verify_cancel_reservation(**kwargs)
    except ValueError as exc:
        assert "already been consumed" in str(exc)
    else:
        raise AssertionError("A baseline observation must not be reusable")

    assert len(environment.calls) == calls_after_first_verification
    assert budget.dispatched_calls == budget_after_first_verification
    assert journal.records[-1][0] == "reconciliation_baseline_reuse_rejected"


def test_reconciliation_rejects_baseline_from_different_mutation_dispatch():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment({
        "reservation_id": "EHGLP3",
        "status": None,
        "payment_history": [{"payment_id": "card-1", "amount": 125}],
    })
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=4)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )
    baseline = observer.capture_cancel_reservation_baseline(
        reservation_id="EHGLP3", dispatch_id="mutation-dispatch-A"
    )
    try:
        observer.verify_cancel_reservation(
            reservation_id="EHGLP3",
            pre_mutation_reservation=baseline.snapshot,
            pre_mutation_observation_sha256=baseline.observation_sha256,
            pre_mutation_dispatch_id=baseline.dispatch_id,
            dispatch_id="mutation-dispatch-B",
        )
    except ValueError as exc:
        assert "different mutation dispatch" in str(exc)
    else:
        raise AssertionError("Cross-dispatch baseline evidence must be rejected")

    assert len(environment.calls) == 1  # only the baseline READ occurred
    assert budget.dispatched_calls == 1
    assert journal.records[-1][0] == "reconciliation_baseline_dispatch_rejected"


def test_reconciliation_read_only_tool_state_change_forces_inconclusive():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    class MutatingReadEnvironment(FakeReservationEnvironment):
        def use_tool(self, name, **kwargs):
            result = super().use_tool(name, **kwargs)
            self.agent_hash = "unexpected-mutated-state"
            return result

    environment = MutatingReadEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    result = observer.verify_cancel_reservation(reservation_id="EHGLP3")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert "changed the benchmark DB fingerprint" in result.verification.reason
    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1
    assert any(event == "reconciliation_read_only_violation" for event, _ in journal.records)


def test_reconciliation_unavailable_fingerprints_force_inconclusive():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    class UnfingerprintableEnvironment(FakeReservationEnvironment):
        def get_db_hash(self):
            raise RuntimeError("fingerprint unavailable")

    environment = UnfingerprintableEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    result = observer.verify_cancel_reservation(reservation_id="EHGLP3")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert "fingerprints are unavailable" in result.verification.reason
    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1
    assert any(event == "reconciliation_fingerprint_unavailable" for event, _ in journal.records)


def test_retail_reconciliation_fails_closed_on_read_only_fingerprint_change():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    class MutatingRetailReadEnvironment(FakeReservationEnvironment):
        def use_tool(self, name, **kwargs):
            self.calls.append((name, kwargs))
            self.agent_hash = "unexpected-retail-read-mutation"
            return {
                "order_id": "ORDER-1",
                "status": "cancelled",
                "payment_history": [
                    {"transaction_type": "payment", "payment_method_id": "card-1", "amount": "50.00"},
                    {"transaction_type": "refund", "payment_method_id": "card-1", "amount": "50.00"},
                ],
            }

    environment = MutatingRetailReadEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    result = observer.verify_cancel_pending_order(order_id="ORDER-1")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert "changed the benchmark DB fingerprint" in result.verification.reason
    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1
    assert any(event == "reconciliation_read_only_violation" for event, _ in journal.records)
    assert journal.records[0][1]["dispatch_id"]


def test_reconciliation_fails_closed_when_fingerprint_surfaces_are_inconsistent():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    class InconsistentFingerprintEnvironment(FakeReservationEnvironment):
        def __init__(self, reservation):
            super().__init__(reservation)
            self.fingerprint_calls = 0

        def get_db_hash(self):
            self.fingerprint_calls += 1
            return "agent-state" if self.fingerprint_calls == 1 else None

        def get_user_db_hash(self):
            return None

    environment = InconsistentFingerprintEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    observer = TauBenchReconciliationObserver(
        environment=environment,
        journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=2),
    )

    result = observer.verify_cancel_reservation(reservation_id="EHGLP3")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert "fingerprints are unavailable" in result.verification.reason
    assert any(event == "reconciliation_fingerprint_unavailable" for event, _ in journal.records)


def test_retail_reconciliation_fails_closed_when_fingerprints_unavailable():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    class UnfingerprintableRetailEnvironment(FakeReservationEnvironment):
        def get_db_hash(self):
            raise RuntimeError("fingerprint unavailable")

        def use_tool(self, name, **kwargs):
            self.calls.append((name, kwargs))
            return {
                "order_id": "ORDER-1",
                "status": "cancelled",
                "payment_history": [
                    {"transaction_type": "payment", "payment_method_id": "card-1", "amount": "50.00"},
                    {"transaction_type": "refund", "payment_method_id": "card-1", "amount": "50.00"},
                ],
            }

    environment = UnfingerprintableRetailEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    result = observer.verify_cancel_pending_order(order_id="ORDER-1")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert "fingerprints are unavailable" in result.verification.reason
    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1
    assert any(event == "reconciliation_fingerprint_unavailable" for event, _ in journal.records)


def test_reconciliation_observer_returns_inconclusive_on_unknown_read_outcome():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment(
        _cancelled_reservation(), error=RuntimeError("read failed")
    )
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    result = observer.verify_cancel_reservation(reservation_id="EHGLP3")

    assert result.verification.status is PostconditionStatus.INCONCLUSIVE
    assert result.observation_sha256 is None
    assert [event for event, _ in journal.records] == [
        "reconciliation_observation_dispatching",
        "reconciliation_observation_outcome_unknown",
    ]
    assert budget.dispatched_calls == 1


def test_reconciliation_observer_fails_closed_if_read_only_semantics_unavailable():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment(
        _cancelled_reservation(), tool_type="generic"
    )
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=2)
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.verify_cancel_reservation(reservation_id="EHGLP3")
    except RuntimeError as exc:
        assert "not confirmed READ-only" in str(exc)
    else:
        raise AssertionError("Expected reconciliation to fail closed")

    assert environment.calls == []
    assert budget.dispatched_calls == 0
    assert journal.records == []


def test_reconciliation_observer_budget_exhaustion_blocks_before_read_dispatch():
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, BenchmarkToolBudgetError, TauBenchReconciliationObserver,
    )

    environment = FakeReservationEnvironment(_cancelled_reservation())
    journal = FakeJournal()
    budget = BenchmarkToolBudget(max_calls=1)
    budget.reserve_call(tool_name="cancel_reservation", call_kind="agent")
    observer = TauBenchReconciliationObserver(
        environment=environment, journal=journal, tool_budget=budget
    )

    try:
        observer.verify_cancel_reservation(reservation_id="EHGLP3")
    except BenchmarkToolBudgetError:
        pass
    else:
        raise AssertionError("Expected observation to be blocked by shared budget")

    assert environment.calls == []
    assert budget.dispatched_calls == 1
    assert journal.records[0][0] == "reconciliation_observation_blocked"
