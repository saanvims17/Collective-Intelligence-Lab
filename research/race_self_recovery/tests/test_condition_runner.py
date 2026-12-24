import pytest

from race_recovery.condition_runner import (
    CONDITION_SPECS,
    ConditionId,
    ResourceLimits,
    TrialConfig,
    assert_c3_c4_parity,
    assert_shared_model_budget,
    build_condition_plan,
    build_dry_run_manifest,
    resolve_condition_route,
    resolve_trial_matrix_routes,
)
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix


def make_config(**updates):
    values = {
        "task_id": "19",
        "benchmark": "tau-bench-2.0-airline",
        "benchmark_revision": "9daa383b5fe51615248e320759c86a9e100ba5fa",
        "model_tag": "qwen3.5:9b",
        "model_digest": "sha256:verified-later",
        "prompt_bundle_sha256": "prompt-hash",
        "tool_schema_sha256": "schema-hash",
        "seed": 17,
        "resources": ResourceLimits(
            max_model_calls=12,
            max_input_tokens_per_call=1024,
            max_output_tokens_per_call=512,
            max_total_input_tokens=12288,
            max_total_output_tokens=6144,
            max_tool_calls=30,
            max_steps=40,
            max_errors=5,
        ),
        "fault_world": "commit_then_response_lost",
    }
    values.update(updates)
    return TrialConfig(**values)


def test_registry_defines_c0_to_c4_and_never_replays_cancel_mutation():
    assert set(CONDITION_SPECS) == set(ConditionId)
    assert all(
        spec.mutation_retry_policy != "blind_retry"
        for spec in CONDITION_SPECS.values()
    )
    assert CONDITION_SPECS[ConditionId.C0].fault_injection is False
    assert CONDITION_SPECS[ConditionId.C4].journal_requirement == "durable_execution_journal"


def test_dry_run_manifest_contains_all_conditions_without_authorizing_inference():
    manifest = build_dry_run_manifest(make_config())
    assert manifest["status"] == "DRY_RUN_ONLY"
    assert manifest["inference_authorized"] is False
    assert [item["condition_id"] for item in manifest["conditions"]] == [
        "C0", "C1", "C2", "C3", "C4"
    ]


def test_condition_plan_requires_fault_world_for_faulted_conditions():
    with pytest.raises(ValueError, match="requires an explicit matched fault_world"):
        build_condition_plan(
            ConditionId.C3,
            make_config(fault_world=None),
        )


def test_c3_c4_parity_accepts_identical_configs_and_rejects_budget_mismatch():
    config = make_config()
    assert_c3_c4_parity(config, config)
    changed = make_config(
        resources=ResourceLimits(
            max_model_calls=13,
            max_input_tokens_per_call=1024,
            max_output_tokens_per_call=512,
            max_total_input_tokens=13312,
            max_total_output_tokens=6656,
            max_tool_calls=30,
            max_steps=40,
            max_errors=5,
        )
    )
    with pytest.raises(ValueError, match="resources"):
        assert_c3_c4_parity(config, changed)


def test_shared_model_budget_requires_object_identity():
    budget = object()

    class Participant:
        def __init__(self, value):
            self._race_budget = value

    assert_shared_model_budget([Participant(budget), Participant(budget)], budget)
    with pytest.raises(ValueError, match="does not share"):
        assert_shared_model_budget([Participant(object())], budget)


def test_routes_are_distinct_and_never_authorize_execution():
    c3 = resolve_condition_route(build_condition_plan("C3", make_config()))
    c4 = resolve_condition_route(build_condition_plan("C4", make_config()))
    assert c3.executor_key == "independent_verify_baseline"
    assert c4.executor_key == "race_runtime_assurance"
    assert c3.executor_key != c4.executor_key
    # Compare the shared experimental capabilities, while allowing the
    # condition-specific trace implementation to differ by design.
    c3_shared = set(c3.required_capabilities) - {"baseline_trace"}
    c4_shared = set(c4.required_capabilities) - {"durable_execution_journal"}
    assert c3_shared == c4_shared
    assert "baseline_trace" in c3.required_capabilities
    assert "durable_execution_journal" in c4.required_capabilities
    assert c3.to_dict()["execution_authorized"] is False
    assert c4.to_dict()["execution_authorized"] is False


def test_matrix_routing_preserves_assignments_and_is_route_only():
    config = make_config()
    matrix = build_trial_matrix(
        [TrialUnit(config=config, replicate=0)],
        conditions=("C3", "C4"),
    )
    routes = resolve_trial_matrix_routes(matrix)
    assert len(routes) == 2
    assert {route["condition_id"] for route in routes} == {"C3", "C4"}
    assert {route["executor_key"] for route in routes} == {
        "independent_verify_baseline", "race_runtime_assurance"
    }
    assert all(route["status"] == "ROUTE_ONLY" for route in routes)
    assert all(route["execution_authorized"] is False for route in routes)


def test_matrix_router_rejects_inference_authorized_or_duplicate_assignments():
    matrix = build_trial_matrix(
        [TrialUnit(config=make_config(), replicate=0)],
        conditions=("C3", "C4"),
    )
    authorized = dict(matrix, inference_authorized=True)
    with pytest.raises(ValueError, match="inference_authorized=false"):
        resolve_trial_matrix_routes(authorized)

    duplicate = dict(matrix, assignments=matrix["assignments"] + [matrix["assignments"][0]])
    with pytest.raises(ValueError, match="unique"):
        resolve_trial_matrix_routes(duplicate)
