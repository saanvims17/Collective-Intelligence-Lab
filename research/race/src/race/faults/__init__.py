"""Fault injection and evaluator-only ground truth for RACE.

Keep injector loading lazy: injector imports workflow/experiment modules, and
eagerly importing it here creates a package-initialization cycle.
"""
from race.faults.models import FaultType, ExperimentRecord, FaultInjectionError


def inject_faults(*args, **kwargs):
    """Lazily import and delegate to the fault injector."""
    from race.faults.injector import inject_faults as _inject_faults

    return _inject_faults(*args, **kwargs)


__all__ = ["FaultType", "ExperimentRecord", "FaultInjectionError", "inject_faults"]
