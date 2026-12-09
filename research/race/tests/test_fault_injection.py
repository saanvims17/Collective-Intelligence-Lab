from __future__ import annotations

import pytest

from race.experiments.runner import run_synthetic_experiment
from race.experiments.workflow import build_synthetic_workflow
from race.faults.injector import inject_faults
from race.faults.models import FaultInjectionError, FaultType


def test_workflow_generation_is_deterministic_for_same_seed():
    first = build_synthetic_workflow(41)
    second = build_synthetic_workflow(41)
    assert first == second
    assert first.topological_order() == second.topological_order()


def test_injection_is_deterministic_and_targets_the_expected_stage():
    fault = FaultType.CODE_GENERATION_DEFECT
    first = run_synthetic_experiment(seed=17, fault_types=[fault])
    second = run_synthetic_experiment(seed=17, fault_types=[fault])
    assert first == second
    target_id = first.manifest.directly_corrupted_artifact_ids[0]
    assert first.agent_view[target_id].stage == "code_generation"
    assert "observed-result" in first.agent_view[target_id].payload


def test_potential_impact_is_not_equivalent_to_actual_invalidity():
    record = run_synthetic_experiment(
        seed=5, fault_types=[FaultType.TOOL_OUTPUT_CORRUPTION]
    )
    target = "tool_output"
    assert record.oracle.directly_corrupted_artifact_ids == {target}
    assert "verification_report" in record.manifest.potentially_affected_artifact_ids
    assert "verification_report" not in record.oracle.actually_invalid_artifact_ids
    assert record.oracle.actually_invalid_artifact_ids == {target}


def test_semantic_propagation_marks_only_oracle_invalid_descendants():
    record = run_synthetic_experiment(
        seed=23, fault_types=[FaultType.RETRIEVAL_CONTAMINATION]
    )
    assert record.oracle.directly_corrupted_artifact_ids == {"retrieved_evidence"}
    assert "final_result" in record.manifest.potentially_affected_artifact_ids
    assert "final_result" in record.oracle.actually_invalid_artifact_ids
    assert "execution_state" not in record.oracle.actually_invalid_artifact_ids


def test_compound_faults_record_each_direct_target_and_union_their_impact():
    record = run_synthetic_experiment(
        seed=99,
        fault_types=[
            FaultType.RETRIEVAL_CONTAMINATION,
            FaultType.EXECUTION_STATE_DRIFT,
        ],
    )
    assert record.oracle.directly_corrupted_artifact_ids == {
        "retrieved_evidence", "execution_state"
    }
    assert record.oracle.directly_corrupted_artifact_ids <= record.oracle.actually_invalid_artifact_ids
    assert "final_result" in record.manifest.potentially_affected_artifact_ids


def test_oracle_labels_are_separate_from_agent_visible_artifacts():
    record = run_synthetic_experiment(
        seed=7, fault_types=[FaultType.SCHEMA_ERROR]
    )
    assert not hasattr(record.agent_view, "oracle")
    assert not hasattr(record.agent_view, "manifest")
    assert all(not hasattr(item, "is_valid") for item in record.agent_view.values())
    assert "schema" in record.agent_view
    assert "schema" in record.oracle.actually_invalid_artifact_ids


def test_empty_or_duplicate_fault_requests_are_rejected():
    workflow = build_synthetic_workflow(3)
    with pytest.raises(FaultInjectionError):
        inject_faults(workflow, [], seed=3)
    with pytest.raises(FaultInjectionError):
        inject_faults(
            workflow,
            [FaultType.SCHEMA_ERROR, FaultType.SCHEMA_ERROR],
            seed=3,
        )



def test_experiment_outputs_keep_agent_view_and_oracle_in_separate_files(tmp_path):
    import json

    from race.experiments.runner import write_experiment_record

    record = run_synthetic_experiment(
        seed=31, fault_types=[FaultType.RETRIEVAL_CONTAMINATION]
    )
    paths = write_experiment_record(record, tmp_path)
    assert set(paths) == {
        "agent_view.json", "manifest.json", "oracle_labels.json"
    }
    agent_data = json.loads(paths["agent_view.json"].read_text())
    manifest_data = json.loads(paths["manifest.json"].read_text())
    oracle_data = json.loads(paths["oracle_labels.json"].read_text())
    assert "actually_invalid_artifact_ids" not in agent_data
    assert "oracle" not in agent_data
    assert manifest_data["seed"] == 31
    assert "actually_invalid_artifact_ids" in oracle_data



@pytest.mark.parametrize(
    ("fault_type", "expected_stage"),
    [
        (FaultType.REQUIREMENTS_CORRUPTION, "requirements"),
        (FaultType.RETRIEVAL_CONTAMINATION, "retrieval"),
        (FaultType.PLANNING_ERROR, "planning"),
        (FaultType.SCHEMA_ERROR, "schema"),
        (FaultType.CODE_GENERATION_DEFECT, "code_generation"),
        (FaultType.TOOL_OUTPUT_CORRUPTION, "tool_execution"),
        (FaultType.TEST_ORACLE_DEFECT, "testing"),
        (FaultType.EXECUTION_STATE_DRIFT, "execution"),
    ],
)
def test_each_fault_type_targets_its_declared_stage(fault_type, expected_stage):
    record = run_synthetic_experiment(seed=101, fault_types=[fault_type])
    target_id = next(iter(record.oracle.directly_corrupted_artifact_ids))
    assert record.agent_view[target_id].stage == expected_stage
    # The agent sees the altered artifact content, not the fault's label.
    assert fault_type.value not in record.agent_view[target_id].payload
