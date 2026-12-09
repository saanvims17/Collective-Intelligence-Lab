from __future__ import annotations

from types import SimpleNamespace

import pytest

from race.experiments.objective_scope_sensitivity import (
    compare_scope_action_plans_at_targets,
    run_reliability_target_sensitivity,
    summarize_reliability_target_sensitivity,
    SensitivityExecution,
)


def _row(target, scope, scenario, feasible, plan=None, cost=None):
    return SensitivityExecution(
        reliability_target=target, scope_id=scope, scenario_id=scenario,
        group_id="g1", feasible=feasible,
        failure_reason=None if feasible else "infeasible",
        action_plan=plan,
        predicted_objective_reliability=0.99 if feasible else None,
        predicted_task_reliability=0.99 if feasible else None,
        predicted_all_artifact_reliability=0.8 if feasible else None,
        realized_task_success=True if feasible else None,
        realized_objective_success=True if feasible else None,
        realized_all_artifact_success=False if feasible else None,
        total_cost=cost, recomputation_count=2 if feasible else None,
        objective_reliability_margin=0.01 if feasible else None,
    )


def test_sensitivity_summary_retains_infeasible_scenarios():
    rows = (
        _row(0.99, "TASK_ONLY", "s1", True, (("final_result", "PRESERVE"),), 1.0),
        _row(0.99, "TASK_ONLY", "s2", False),
    )
    summary = summarize_reliability_target_sensitivity(rows)[0]
    assert summary["scenario_count"] == 2
    assert summary["feasible_count"] == 1
    assert summary["infeasible_count"] == 1
    assert summary["feasibility_rate"] == 0.5


def test_scope_plan_comparison_uses_only_matched_feasible_scenarios():
    rows = (
        _row(0.99, "TASK_ONLY", "s1", True, (("x", "PRESERVE"),), 1.0),
        _row(0.99, "TASK_ONLY", "s2", False),
        _row(0.99, "CRITICAL_SCOPE", "s1", True, (("x", "RECOMPUTE"),), 2.0),
        _row(0.99, "CRITICAL_SCOPE", "s3", True, (("x", "PRESERVE"),), 1.0),
    )
    result = compare_scope_action_plans_at_targets(rows)[0]
    assert result["matched_feasible_count"] == 1
    assert result["action_plan_changed_count"] == 1
    assert result["unmatched_feasible_scenario_count"] == 1


def test_invalid_reliability_target_is_rejected():
    with pytest.raises(ValueError, match="finite and in"):
        run_reliability_target_sensitivity(
            (SimpleNamespace(scenario_id="s1", group_id="g1"),),
            reliability_targets=(0.0,),
        )

def test_sensitivity_invokes_conditioned_race_only(monkeypatch):
    from race.experiments import objective_scope_sensitivity as sensitivity
    from race.recovery.methods import RecoveryMethod
    from race.recovery.planner import RecoveryAction

    calls = []

    def fake_run_controlled_recovery(scenarios, **kwargs):
        calls.append(kwargs["methods"])
        execution = SimpleNamespace(
            decisions=(
                SimpleNamespace(
                    artifact_id="final_result",
                    action=RecoveryAction.PRESERVE,
                ),
            ),
            predicted_objective_success_probability=0.99,
            predicted_task_success_probability=0.99,
            predicted_all_artifact_success_probability=0.90,
            run=SimpleNamespace(
                task_success=True,
                cost=SimpleNamespace(total_cost=1.0),
            ),
            realized_objective_success=True,
            realized_plan_success=False,
            objective_reliability_margin=0.01,
        )
        return (execution,)

    monkeypatch.setattr(
        sensitivity, "OBJECTIVE_SCOPE_CONFIGS", {"TASK_ONLY": ("final_result",)}
    )
    monkeypatch.setattr(
        sensitivity, "run_controlled_recovery", fake_run_controlled_recovery
    )

    rows = sensitivity.run_reliability_target_sensitivity(
        (SimpleNamespace(scenario_id="s1", group_id="g1"),),
        reliability_targets=(0.90,),
    )

    assert calls == [(RecoveryMethod.CONDITIONED_RACE,)]
    assert len(rows) == 1
    assert rows[0].feasible is True


def test_conditioned_optimizer_infeasibility_is_recorded(monkeypatch):
    from race.experiments import objective_scope_sensitivity as sensitivity
    from race.recovery.methods import RecoveryMethod

    def fake_run_controlled_recovery(scenarios, **kwargs):
        assert kwargs["methods"] == (RecoveryMethod.CONDITIONED_RACE,)
        raise ValueError(
            "No action plan meets objective reliability target 0.975000"
        )

    monkeypatch.setattr(
        sensitivity, "OBJECTIVE_SCOPE_CONFIGS", {"TASK_ONLY": ("final_result",)}
    )
    monkeypatch.setattr(
        sensitivity, "run_controlled_recovery", fake_run_controlled_recovery
    )

    rows = sensitivity.run_reliability_target_sensitivity(
        (SimpleNamespace(scenario_id="s1", group_id="g1"),),
        reliability_targets=(0.975,),
    )

    assert len(rows) == 1
    assert rows[0].feasible is False
    assert "0.975000" in rows[0].failure_reason


def test_unrelated_value_error_is_not_swallowed(monkeypatch):
    from race.experiments import objective_scope_sensitivity as sensitivity
    from race.recovery.methods import RecoveryMethod

    def fake_run_controlled_recovery(scenarios, **kwargs):
        assert kwargs["methods"] == (RecoveryMethod.CONDITIONED_RACE,)
        raise ValueError("Unexpected malformed scenario")

    monkeypatch.setattr(
        sensitivity, "OBJECTIVE_SCOPE_CONFIGS", {"TASK_ONLY": ("final_result",)}
    )
    monkeypatch.setattr(
        sensitivity, "run_controlled_recovery", fake_run_controlled_recovery
    )

    with pytest.raises(ValueError, match="Unexpected malformed scenario"):
        sensitivity.run_reliability_target_sensitivity(
            (SimpleNamespace(scenario_id="s1", group_id="g1"),),
            reliability_targets=(0.90,),
        )

