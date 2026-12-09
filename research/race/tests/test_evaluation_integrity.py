from dataclasses import replace
import json

from race.evaluation.integrity import audit_benchmark_dataset
from race.experiments.benchmark import generate_benchmark_dataset, write_benchmark_dataset


def _dataset():
    return generate_benchmark_dataset(
        seeds=range(1000, 1040),
        max_faults_per_scenario=1,
        split_seed=2026,
    )


def test_integrity_audit_reports_counts_and_group_isolation():
    report = audit_benchmark_dataset(_dataset())
    assert report.passed
    assert report.scenario_count == 40 * 9
    assert report.group_count == 40
    assert sum(report.fault_scenario_counts.values()) == 40 * 8
    assert sum(
        sum(counts.values()) for counts in report.split_fault_scenario_counts.values()
    ) == 40 * 8


def test_serialized_dataset_passes_trust_boundary_audit(tmp_path):
    dataset = _dataset()
    root = write_benchmark_dataset(dataset, tmp_path)
    report = audit_benchmark_dataset(dataset, serialized_root=root)
    assert report.passed


def test_serialized_agent_view_detects_evaluator_key_leakage(tmp_path):
    dataset = _dataset()
    root = write_benchmark_dataset(dataset, tmp_path)
    scenario = dataset.scenarios[0]
    path = root / "scenarios" / scenario.scenario_id / "agent_view.json"
    payload = json.loads(path.read_text())
    payload["oracle_labels"] = {"actually_invalid_artifact_ids": []}
    path.write_text(json.dumps(payload))
    report = audit_benchmark_dataset(dataset, serialized_root=root)
    assert not report.passed
    assert any("evaluator-only keys" in issue for issue in report.issues)


def test_serialized_missing_file_is_reported(tmp_path):
    dataset = _dataset()
    root = write_benchmark_dataset(dataset, tmp_path)
    scenario = dataset.scenarios[0]
    (root / "scenarios" / scenario.scenario_id / "manifest.json").unlink()
    report = audit_benchmark_dataset(dataset, serialized_root=root)
    assert any("manifest file is missing" in issue for issue in report.issues)


def test_split_prevalence_warnings_are_exposed():
    dataset = generate_benchmark_dataset(
        seeds=[1],
        fault_types=[],
        max_faults_per_scenario=1,
        include_clean_control=True,
    )
    report = audit_benchmark_dataset(dataset)
    assert report.passed
    assert any("split is empty" in warning for warning in report.warnings)
    assert any("no faulted scenarios" in warning for warning in report.warnings)


def test_report_is_json_serializable():
    report = audit_benchmark_dataset(_dataset())
    assert report.to_dict()["passed"] is True


def test_serialized_oracle_tampering_is_detected(tmp_path):
    dataset = _dataset()
    root = write_benchmark_dataset(dataset, tmp_path)
    scenario = next(item for item in dataset.scenarios if item.fault_types)
    path = root / "scenarios" / scenario.scenario_id / "oracle_labels.json"
    path.write_text(json.dumps({
        "directly_corrupted_artifact_ids": [],
        "actually_invalid_artifact_ids": [],
    }))
    report = audit_benchmark_dataset(dataset, serialized_root=root)
    assert not report.passed
    assert any("serialized oracle_labels does not match" in issue for issue in report.issues)


def test_serialized_manifest_tampering_is_detected(tmp_path):
    dataset = _dataset()
    root = write_benchmark_dataset(dataset, tmp_path)
    scenario = dataset.scenarios[0]
    path = root / "scenarios" / scenario.scenario_id / "manifest.json"
    payload = json.loads(path.read_text())
    payload["split"] = "test"
    path.write_text(json.dumps(payload))
    report = audit_benchmark_dataset(dataset, serialized_root=root)
    assert not report.passed
    assert any("serialized manifest does not match" in issue for issue in report.issues)
