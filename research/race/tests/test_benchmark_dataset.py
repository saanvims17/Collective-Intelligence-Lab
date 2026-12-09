from __future__ import annotations

import json
from dataclasses import replace

import pytest

from race.experiments.benchmark import (
    generate_benchmark_dataset,
    write_benchmark_dataset,
)
from race.faults.models import FaultType


def test_generator_is_deterministic_and_includes_clean_single_and_compound_cases():
    faults = [FaultType.RETRIEVAL_CONTAMINATION, FaultType.SCHEMA_ERROR]
    first = generate_benchmark_dataset([11], fault_types=faults, max_faults_per_scenario=2)
    second = generate_benchmark_dataset([11], fault_types=faults, max_faults_per_scenario=2)

    assert first.dataset_id == second.dataset_id
    assert first.scenarios == second.scenarios
    assert len(first.scenarios) == 4
    assert first.scenarios[0].fault_types == ()
    assert sum(len(item.fault_types) == 1 for item in first.scenarios) == 2
    assert sum(len(item.fault_types) == 2 for item in first.scenarios) == 1


def test_variants_of_same_base_workflow_are_kept_in_one_group_and_split():
    dataset = generate_benchmark_dataset(
        [3, 4, 5],
        fault_types=[FaultType.SCHEMA_ERROR],
        max_faults_per_scenario=1,
    )
    for seed in (3, 4, 5):
        variants = [item for item in dataset.scenarios if item.seed == seed]
        assert len({item.group_id for item in variants}) == 1
        assert len({item.split for item in variants}) == 1


def test_clean_control_has_no_invalid_labels():
    dataset = generate_benchmark_dataset(
        [17], fault_types=[FaultType.SCHEMA_ERROR], max_faults_per_scenario=1
    )
    clean = next(item for item in dataset.scenarios if not item.fault_types)
    assert clean.record.oracle.actually_invalid_artifact_ids == frozenset()
    assert clean.record.oracle.directly_corrupted_artifact_ids == frozenset()
    assert len(clean.record.agent_view) == 10


def test_compound_scenario_preserves_separate_direct_and_propagated_labels():
    dataset = generate_benchmark_dataset(
        [29],
        fault_types=[
            FaultType.RETRIEVAL_CONTAMINATION,
            FaultType.EXECUTION_STATE_DRIFT,
        ],
        max_faults_per_scenario=2,
    )
    compound = next(item for item in dataset.scenarios if len(item.fault_types) == 2)
    assert compound.record.oracle.directly_corrupted_artifact_ids == {
        "retrieved_evidence", "execution_state"
    }
    assert compound.record.oracle.directly_corrupted_artifact_ids <= (
        compound.record.oracle.actually_invalid_artifact_ids
    )


def test_writer_separates_agent_manifest_and_oracle_files(tmp_path):
    dataset = generate_benchmark_dataset(
        [31], fault_types=[FaultType.RETRIEVAL_CONTAMINATION], max_faults_per_scenario=1
    )
    root = write_benchmark_dataset(dataset, tmp_path)
    root_manifest = json.loads((root / "dataset_manifest.json").read_text())
    assert root_manifest["scenario_count"] == 2

    entry = root_manifest["scenarios"][1]
    agent_data = json.loads((root / entry["agent_view"]).read_text())
    oracle_data = json.loads((root / entry["oracle_labels"]).read_text())
    manifest_data = json.loads((root / entry["manifest"]).read_text())
    assert "actually_invalid_artifact_ids" not in agent_data
    assert "fault_types" not in agent_data
    assert "actually_invalid_artifact_ids" in oracle_data
    assert "fault_types" in manifest_data


def test_writer_refuses_to_overwrite_existing_dataset(tmp_path):
    dataset = generate_benchmark_dataset(
        [41], fault_types=[FaultType.SCHEMA_ERROR], max_faults_per_scenario=1
    )
    write_benchmark_dataset(dataset, tmp_path)
    with pytest.raises(FileExistsError):
        write_benchmark_dataset(dataset, tmp_path)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"seeds": []},
        {"seeds": [1, 1]},
        {"seeds": [True]},
        {"seeds": [1], "max_faults_per_scenario": 0},
        {"seeds": [1], "fault_types": [], "include_clean_control": False},
        {"seeds": [1], "fault_types": [FaultType.SCHEMA_ERROR, FaultType.SCHEMA_ERROR]},
        {"seeds": [1], "fault_types": ["schema_error"]},
        {"seeds": [1], "split_seed": True},
    ],
)
def test_generator_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        seeds = kwargs.pop("seeds")
        generate_benchmark_dataset(seeds, **kwargs)


def test_group_splits_are_not_required_to_have_exact_hash_space_quotas():
    dataset = generate_benchmark_dataset(
        [1, 2, 3],
        fault_types=[FaultType.SCHEMA_ERROR],
        max_faults_per_scenario=1,
    )
    assert sum(item["scenario_count"] for item in dataset.split_summary.values()) == 6
    assert sum(item["group_count"] for item in dataset.split_summary.values()) == 3



def test_dataset_rejects_invalid_split_and_manifest_identity():
    dataset = generate_benchmark_dataset(
        [53], fault_types=[FaultType.SCHEMA_ERROR], max_faults_per_scenario=1
    )
    scenario = dataset.scenarios[0]
    with pytest.raises(ValueError, match="scenario split"):
        replace(dataset, scenarios=(replace(scenario, split="validation"), *dataset.scenarios[1:]))
    with pytest.raises(ValueError, match="manifest task_id"):
        bad_record = replace(
            scenario.record,
            manifest=replace(scenario.record.manifest, task_id="wrong-task-id"),
        )
        replace(dataset, scenarios=(replace(scenario, record=bad_record), *dataset.scenarios[1:]))
