"""Reproducible synthetic experiment fixtures and benchmark generation.

Benchmark generation imports the experiment runner, which itself depends on
workflow and fault-injection modules. Resolve benchmark exports lazily so
importing the lower-level workflow package cannot recurse into the runner.
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "BenchmarkDataset",
    "BenchmarkScenario",
    "generate_benchmark_dataset",
    "write_benchmark_dataset",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from race.experiments import benchmark

        return getattr(benchmark, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
