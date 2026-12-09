"""Small public entry point for reproducible synthetic RACE experiments."""
from __future__ import annotations

from collections.abc import Iterable

from race.experiments.workflow import build_synthetic_workflow
from race.faults.injector import inject_faults
from race.faults.models import ExperimentRecord, FaultType


def run_synthetic_experiment(
    *, seed: int, fault_types: Iterable[FaultType]
) -> ExperimentRecord:
    workflow = build_synthetic_workflow(seed)
    return inject_faults(workflow, fault_types, seed=seed)
