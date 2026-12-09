from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def test_core_packages_import_without_circular_initialization():
    source_root = Path(__file__).resolve().parents[1] / "src"
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        str(source_root) if not existing else f"{source_root}{os.pathsep}{existing}"
    )
    script = """
import race
from race.faults import FaultType, inject_faults
from race.faults.injector import inject_faults as direct_inject
from race.experiments import BenchmarkDataset, generate_benchmark_dataset
from race.experiments.workflow import SyntheticWorkflow
from race.validity.observations import ArtifactObservationBatch
from race.recovery.conditioned import ConditionedRecoveryReliabilityAdapter
assert inject_faults is direct_inject or callable(inject_faults)
assert FaultType is not None
assert BenchmarkDataset is not None
assert callable(generate_benchmark_dataset)
assert SyntheticWorkflow is not None
assert ArtifactObservationBatch is not None
assert ConditionedRecoveryReliabilityAdapter is not None
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=source_root.parent.parent.parent,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
