"""Safety-gate tests for the Ollama feasibility orchestrator."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.ollama_experiment import run_ollama_task  # noqa: E402


def test_orchestrator_refuses_execution_without_config_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": False},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("An executor must not be invoked before approval.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )


def test_orchestrator_requires_explicit_call_site_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": True},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("The call-site approval gate must block execution.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )
