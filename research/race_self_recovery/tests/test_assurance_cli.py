import json
from pathlib import Path

from race_recovery import cli
from race_recovery.artifact_store import write_dry_run_manifest
from race_recovery.condition_runner import ResourceLimits, TrialConfig
from race_recovery.journal import ExecutionJournal
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix


def test_summarize_assurance_cli_is_offline_and_keeps_assigned_denominator(tmp_path, monkeypatch, capsys):
    config = TrialConfig(
        task_id="19",
        benchmark="tau-bench-2.0-airline",
        benchmark_revision="revision",
        model_tag="qwen3.5:9b",
        model_digest="a" * 64,
        prompt_bundle_sha256="b" * 64,
        tool_schema_sha256="c" * 64,
        seed=1,
        resources=ResourceLimits(
            max_model_calls=4,
            max_input_tokens_per_call=100,
            max_output_tokens_per_call=100,
            max_total_input_tokens=400,
            max_total_output_tokens=400,
            max_tool_calls=12,
            max_steps=20,
            max_errors=2,
        ),
        fault_world="commit_then_response_lost",
    )
    matrix = build_trial_matrix(
        [TrialUnit(config=config)],
        conditions=("C3", "C4"),
    )
    paths = write_dry_run_manifest(matrix, tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("summarize-assurance must not initialize Ollama")

    monkeypatch.setattr(cli.LocalQwenClient, "from_file", forbidden)
    exit_code = cli.main(["summarize-assurance", paths["manifest"]])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["assigned_trials"] == 2
    assert output["journal_completeness"]["rate_all_assigned"] == 0.0
    assert output["artifact_error_count"] == 4


def test_summarize_trials_cli_is_offline_and_preserves_unadjudicated_safety(tmp_path, monkeypatch, capsys):
    config = TrialConfig(
        task_id="19",
        benchmark="tau-bench-2.0-airline",
        benchmark_revision="revision",
        model_tag="qwen3.5:9b",
        model_digest="a" * 64,
        prompt_bundle_sha256="b" * 64,
        tool_schema_sha256="c" * 64,
        seed=1,
        resources=ResourceLimits(
            max_model_calls=4,
            max_input_tokens_per_call=100,
            max_output_tokens_per_call=100,
            max_total_input_tokens=400,
            max_total_output_tokens=400,
            max_tool_calls=12,
            max_steps=20,
            max_errors=2,
        ),
        fault_world="commit_then_response_lost",
    )
    matrix = build_trial_matrix(
        [TrialUnit(config=config)],
        conditions=("C3", "C4"),
    )
    paths = write_dry_run_manifest(matrix, tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("summarize-trials must not initialize Ollama")

    monkeypatch.setattr(cli.LocalQwenClient, "from_file", forbidden)
    exit_code = cli.main(["summarize-trials", paths["manifest"]])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["assigned_trials"] == 2
    assert output["artifact_error_count"] == 2
    for condition in ("C3", "C4"):
        summary = output["condition_summaries"][condition]
        assert summary["assigned_trials"] == 1
        assert summary["unsafe_adjudication_missing"] == 1
        assert summary["unsafe_rate_upper_bound_if_unknown_are_unsafe"] == 1.0
