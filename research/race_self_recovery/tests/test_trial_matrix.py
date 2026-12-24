import copy

import pytest

from race_recovery.condition_runner import ConditionId, ResourceLimits, TrialConfig
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix


def make_config(*, task="19", seed=17, fault="commit_then_response_lost"):
    return TrialConfig(
        task_id=task,
        benchmark="tau-bench-2.0-airline",
        benchmark_revision="pinned-test-revision",
        model_tag="qwen3.5:9b",
        model_digest="sha256:test-digest",
        prompt_bundle_sha256="prompt-hash",
        tool_schema_sha256="schema-hash",
        seed=seed,
        resources=ResourceLimits(
            max_model_calls=2,
            max_input_tokens_per_call=100,
            max_output_tokens_per_call=50,
            max_total_input_tokens=200,
            max_total_output_tokens=100,
            max_tool_calls=3,
            max_steps=4,
            max_errors=1,
        ),
        fault_world=fault,
    )


def test_matrix_builds_complete_c0_to_c4_pairs_without_authorizing_inference():
    matrix = build_trial_matrix([
        TrialUnit(make_config(task="42", seed=23), replicate=1),
        TrialUnit(make_config(task="19", seed=17), replicate=0),
    ])
    assert matrix["status"] == "DRY_RUN_ONLY"
    assert matrix["inference_authorized"] is False
    assert matrix["trial_unit_count"] == 2
    assert matrix["pair_count"] == 2
    assert matrix["assignment_count"] == 10
    assert matrix["conditions"] == ["C0", "C1", "C2", "C3", "C4"]
    assert [row["condition_id"] for row in matrix["assignments"][:5]] == [
        "C0", "C1", "C2", "C3", "C4"
    ]
    for pair_id in {row["pair_id"] for row in matrix["assignments"]}:
        rows = [row for row in matrix["assignments"] if row["pair_id"] == pair_id]
        assert len(rows) == 5
        assert len({row["plan"]["trial"]["seed"] for row in rows}) == 1
        assert len({row["plan"]["trial"]["task_id"] for row in rows}) == 1


def test_matrix_is_deterministic_and_independent_of_input_order():
    units = [
        TrialUnit(make_config(task="42", seed=23), replicate=1),
        TrialUnit(make_config(task="19", seed=17), replicate=0),
    ]
    first = build_trial_matrix(units)
    second = build_trial_matrix(reversed(units))
    assert first == second


def test_c3_and_c4_must_be_selected_as_a_pair():
    with pytest.raises(ValueError, match="selected together"):
        build_trial_matrix(
            [TrialUnit(make_config())],
            conditions=[ConditionId.C3],
        )


def test_matrix_rejects_duplicate_trial_units_and_conditions():
    unit = TrialUnit(make_config())
    with pytest.raises(ValueError, match="Duplicate task"):
        build_trial_matrix([unit, unit])
    with pytest.raises(ValueError, match="Duplicate condition"):
        build_trial_matrix([unit], conditions=["C0", "C0"])


def test_faulted_conditions_require_explicit_fault_world():
    unit = TrialUnit(make_config(fault=None))
    with pytest.raises(ValueError, match="requires an explicit matched fault_world"):
        build_trial_matrix([unit], conditions=["C0", "C1"])


def test_selected_c3_c4_assignments_share_identical_trial_configuration():
    matrix = build_trial_matrix(
        [TrialUnit(make_config())],
        conditions=["C4", "C3"],
    )
    c3, c4 = matrix["assignments"]
    assert c3["condition_id"] == "C3"
    assert c4["condition_id"] == "C4"
    assert c3["pair_id"] == c4["pair_id"]
    assert c3["plan"]["trial"] == c4["plan"]["trial"]
    assert c3["plan"]["inference_authorized"] is False
    assert c4["plan"]["inference_authorized"] is False
