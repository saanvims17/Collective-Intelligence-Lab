from __future__ import annotations

import pytest

from race.evaluation.recovery_diagnostics import build_recovery_diagnostics
from race.evaluation.recovery import ArtifactRecoveryOutcome, RecoveryCost, RecoveryMethod, RecoveryRun
from race.recovery.planner import RecoveryAction


def _run(task, group, method, outcomes, cost):
    return RecoveryRun(
        task_id=task, group_id=group, replicate_id="rep-0", method=method,
        fault_types=(), required_artifact_ids=(outcomes[0][0],),
        artifact_outcomes=tuple(ArtifactRecoveryOutcome(*item) for item in outcomes),
        cost=RecoveryCost(llm_cost=cost),
    )


def test_diagnostics_compare_all_artifact_success_and_report_action_audit():
    runs = []
    for index in range(3):
        base = [("final_result", True, RecoveryAction.PRESERVE, True),
                ("stale_cache", False, RecoveryAction.PRESERVE, False)]
        candidate = [("final_result", True, RecoveryAction.PRESERVE, True),
                     ("stale_cache", False, RecoveryAction.RECOMPUTE, True)]
        runs.append(_run(f"t{index}", f"g{index}", RecoveryMethod.RACE, base, 1.0))
        runs.append(_run(f"t{index}", f"g{index}", RecoveryMethod.CONDITIONED_RACE, candidate, 2.0))
    report = build_recovery_diagnostics(
        runs, baseline_method=RecoveryMethod.RACE,
        candidate_method=RecoveryMethod.CONDITIONED_RACE,
        bootstrap_replicates=200, seed=7,
    )
    assert report["matched_execution_count"] == 3
    assert report["independent_group_count"] == 3
    assert report["all_artifact_success"]["baseline_rate"] == 0.0
    assert report["all_artifact_success"]["candidate_rate"] == 1.0
    assert report["all_artifact_success"]["candidate_minus_baseline_difference"] == 1.0
    assert report["total_cost"]["candidate_minus_baseline_difference"] == 1.0
    item = report["artifact_action_audit"]["conditioned_race:stale_cache"]
    assert item["false_preserved_count"] == 0
    assert item["action_counts"] == {"recompute": 3}


def test_diagnostics_reject_mismatched_artifact_sets():
    runs = [
        _run("t1", "g1", RecoveryMethod.RACE, [("a", True, RecoveryAction.PRESERVE, True)], 1),
        _run("t1", "g1", RecoveryMethod.CONDITIONED_RACE, [("b", True, RecoveryAction.PRESERVE, True)], 1),
    ]
    with pytest.raises(ValueError, match="different artifact sets"):
        build_recovery_diagnostics(runs, baseline_method=RecoveryMethod.RACE,
                                   candidate_method=RecoveryMethod.CONDITIONED_RACE,
                                   bootstrap_replicates=200)


def test_diagnostics_reject_group_mismatch():
    runs = [
        _run("t1", "g1", RecoveryMethod.RACE, [("a", True, RecoveryAction.PRESERVE, True)], 1),
        _run("t1", "g2", RecoveryMethod.CONDITIONED_RACE, [("a", True, RecoveryAction.PRESERVE, True)], 1),
    ]
    with pytest.raises(ValueError, match="disagree on group_id"):
        build_recovery_diagnostics(runs, baseline_method=RecoveryMethod.RACE,
                                   candidate_method=RecoveryMethod.CONDITIONED_RACE,
                                   bootstrap_replicates=200)
