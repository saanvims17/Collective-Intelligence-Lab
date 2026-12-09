"""Fault injection and evaluator-only ground truth for RACE."""

from race.faults.injector import inject_faults
from race.faults.models import FaultType, ExperimentRecord, FaultInjectionError

__all__ = ["FaultType", "ExperimentRecord", "FaultInjectionError", "inject_faults"]
