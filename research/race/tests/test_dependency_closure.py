from __future__ import annotations

import pytest

from race.experiments.dependency_closure import backward_dependency_closure
from race.experiments.objective_scope import (
    CRITICAL_SCOPE_ARTIFACTS,
    FULL_RESTORATION_ARTIFACTS,
)
from race.recovery.strategies import SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS


def test_critical_scope_is_exact_backward_closure_of_final_result():
    closure = backward_dependency_closure(
        ("final_result",),
        SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
        FULL_RESTORATION_ARTIFACTS,
    )
    assert closure == frozenset(CRITICAL_SCOPE_ARTIFACTS)


def test_optional_artifacts_are_outside_final_result_semantic_ancestor_closure():
    closure = backward_dependency_closure(
        ("final_result",),
        SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
        FULL_RESTORATION_ARTIFACTS,
    )
    assert "tool_output" not in closure
    assert "execution_state" not in closure


def test_dependency_closure_rejects_unknown_edge_endpoints():
    with pytest.raises(ValueError, match="known artifacts"):
        backward_dependency_closure(
            ("final_result",),
            (("missing", "final_result"),),
            FULL_RESTORATION_ARTIFACTS,
        )
