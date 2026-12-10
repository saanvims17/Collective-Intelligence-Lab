"""Tests for exact stochastic recovery transitions."""

import math

import pytest

from race.v2.probability_models import (
    ArtifactState,
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecoveryAction,
    RecoveryPlan,
    RecomputeReliability,
    exact_transition,
)


def _belief(ids, states):
    return JointIntegrityBelief(ids, states)


def _context(states):
    return SharedExecutionContext(tuple(
        ExecutionContextState(name, probability)
        for name, probability in states
    ))


def test_preserve_only_is_identity_transition():
    ids = ("a", "b")
    belief = _belief(ids, {(True, False): 0.3, (False, True): 0.7})
    result = exact_transition(
        belief,
        _context([("normal", 1.0)]),
        DependencyGraph({"a": (), "b": ("a",)}),
        RecoveryPlan({"a": "preserve", "b": "preserve"}),
        RecomputeReliability({"a": {"normal": 0.8}, "b": {"normal": 0.8}}),
    )
    assert dict(result.probabilities) == dict(belief.probabilities)


def test_recompute_uses_exact_context_conditioned_success_probability():
    belief = _belief(("a",), {(True,): 1.0})
    result = exact_transition(
        belief,
        _context([("normal", 1.0)]),
        DependencyGraph({"a": ()}),
        RecoveryPlan({"a": "recompute"}),
        RecomputeReliability({"a": {"normal": 0.73}}),
    )
    assert result.state_probability((True,)) == pytest.approx(0.73)
    assert result.state_probability((False,)) == pytest.approx(0.27)


def test_invalid_prerequisite_blocks_downstream_recomputation():
    belief = _belief(("parent", "child"), {(False, True): 1.0})
    result = exact_transition(
        belief,
        _context([("normal", 1.0)]),
        DependencyGraph({"parent": (), "child": ("parent",)}),
        RecoveryPlan({"parent": "preserve", "child": "recompute"}),
        RecomputeReliability({"child": {"normal": 1.0}}),
    )
    assert result.state_probability((False, False)) == pytest.approx(1.0)


def test_child_uses_post_action_parent_state_not_initial_state():
    belief = _belief(("parent", "child"), {(False, False): 1.0})
    result = exact_transition(
        belief,
        _context([("normal", 1.0)]),
        DependencyGraph({"parent": (), "child": ("parent",)}),
        RecoveryPlan({"parent": "recompute", "child": "recompute"}),
        RecomputeReliability({
            "parent": {"normal": 1.0},
            "child": {"normal": 1.0},
        }),
    )
    assert result.state_probability((True, True)) == pytest.approx(1.0)


def test_shared_context_produces_correlated_recompute_outcomes():
    # In good context, both succeed; in bad context, both fail.
    belief = _belief(("a", "b"), {(True, True): 1.0})
    result = exact_transition(
        belief,
        _context([("good", 0.91), ("bad", 0.09)]),
        DependencyGraph({"a": (), "b": ()}),
        RecoveryPlan({"a": "recompute", "b": "recompute"}),
        RecomputeReliability({
            "a": {"good": 0.97, "bad": 0.33},
            "b": {"good": 0.97, "bad": 0.33},
        }),
    )
    assert result.state_probability((True, True)) == pytest.approx(0.88309)
    assert result.state_probability((False, False)) == pytest.approx(0.08101)


def test_transition_probability_mass_is_normalized():
    belief = _belief(("a", "b"), {
        (True, True): 0.4,
        (True, False): 0.2,
        (False, True): 0.1,
        (False, False): 0.3,
    })
    result = exact_transition(
        belief,
        _context([("good", 0.6), ("bad", 0.4)]),
        DependencyGraph({"a": (), "b": ("a",)}),
        RecoveryPlan({"a": "recompute", "b": "recompute"}),
        RecomputeReliability({
            "a": {"good": 0.9, "bad": 0.4},
            "b": {"good": 0.8, "bad": 0.2},
        }),
    )
    assert math.fsum(result.probabilities.values()) == pytest.approx(1.0)


def test_graph_rejects_cycles_and_unknown_prerequisites():
    with pytest.raises(ValueError, match="acyclic"):
        DependencyGraph({"a": ("b",), "b": ("a",)})
    with pytest.raises(ValueError, match="unknown prerequisite"):
        DependencyGraph({"a": ("missing",)})


def test_plan_must_cover_exactly_graph_artifacts():
    with pytest.raises(ValueError, match="exactly"):
        exact_transition(
            _belief(("a",), {(True,): 1.0}),
            _context([("normal", 1.0)]),
            DependencyGraph({"a": ()}),
            RecoveryPlan({"other": "preserve"}),
            RecomputeReliability({"a": {"normal": 1.0}}),
        )


def test_recompute_requires_context_reliability_entry():
    with pytest.raises(KeyError, match="missing recompute reliability"):
        exact_transition(
            _belief(("a",), {(True,): 1.0}),
            _context([("normal", 1.0)]),
            DependencyGraph({"a": ()}),
            RecoveryPlan({"a": "recompute"}),
            RecomputeReliability({"a": {"other": 0.9}}),
        )
