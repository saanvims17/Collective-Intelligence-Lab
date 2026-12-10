"""Immutable probability and integrity models for RACE v2."""

from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Callable, Mapping


_PROBABILITY_TOLERANCE = 1e-9


def _validate_probability(value: float, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be a real number")
    probability = float(value)
    if not math.isfinite(probability):
        raise ValueError(f"{field_name} must be finite")
    if not 0.0 <= probability <= 1.0:
        raise ValueError(f"{field_name} must be between 0 and 1 inclusive")
    return probability


def _validate_distribution_total(total: float, *, field_name: str) -> None:
    if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=_PROBABILITY_TOLERANCE):
        raise ValueError(
            f"{field_name} must sum to 1.0 (within "
            f"{_PROBABILITY_TOLERANCE:g}); received {total:.12g}"
        )


@dataclass(frozen=True, slots=True)
class ArtifactState:
    """A complete binary integrity assignment in a declared artifact order.

    True means valid; False means invalid.
    """

    artifact_ids: tuple[str, ...]
    values: tuple[bool, ...]

    def __post_init__(self) -> None:
        artifact_ids = tuple(self.artifact_ids)
        values = tuple(self.values)
        if not artifact_ids:
            raise ValueError("artifact_ids must contain at least one artifact")
        if any(not isinstance(item, str) or not item.strip() for item in artifact_ids):
            raise ValueError("every artifact ID must be a non-empty string")
        if len(set(artifact_ids)) != len(artifact_ids):
            raise ValueError("artifact_ids must be unique")
        if len(values) != len(artifact_ids):
            raise ValueError("values length must match artifact_ids length")
        if any(type(value) is not bool for value in values):
            raise TypeError("every integrity value must be bool")
        object.__setattr__(self, "artifact_ids", artifact_ids)
        object.__setattr__(self, "values", values)

    def is_valid(self, artifact_id: str) -> bool:
        try:
            index = self.artifact_ids.index(artifact_id)
        except ValueError as exc:
            raise KeyError(f"unknown artifact ID: {artifact_id}") from exc
        return self.values[index]

    def as_mapping(self) -> Mapping[str, bool]:
        return MappingProxyType(dict(zip(self.artifact_ids, self.values)))

    def all_valid(self, artifact_ids: tuple[str, ...] | None = None) -> bool:
        selected = self.artifact_ids if artifact_ids is None else tuple(artifact_ids)
        return all(self.is_valid(item) for item in selected)


@dataclass(frozen=True, slots=True)
class JointIntegrityBelief:
    """Normalized joint distribution over complete artifact integrity states.

    Probability keys are boolean tuples ordered exactly as artifact_ids.
    Marginals are derived from this joint distribution, never used to assume
    independence.
    """

    artifact_ids: tuple[str, ...]
    probabilities: Mapping[tuple[bool, ...], float]

    def __post_init__(self) -> None:
        artifact_ids = tuple(self.artifact_ids)
        if not artifact_ids:
            raise ValueError("artifact_ids must contain at least one artifact")
        if any(not isinstance(item, str) or not item.strip() for item in artifact_ids):
            raise ValueError("every artifact ID must be a non-empty string")
        if len(set(artifact_ids)) != len(artifact_ids):
            raise ValueError("artifact_ids must be unique")
        if not isinstance(self.probabilities, Mapping):
            raise TypeError("probabilities must be a mapping")

        validated: dict[tuple[bool, ...], float] = {}
        for raw_state, raw_probability in self.probabilities.items():
            if not isinstance(raw_state, tuple):
                raise TypeError("joint-state keys must be tuples of bool values")
            if len(raw_state) != len(artifact_ids):
                raise ValueError("each joint-state key must match artifact_ids length")
            if any(type(value) is not bool for value in raw_state):
                raise TypeError("joint-state keys must contain only bool values")
            state = tuple(raw_state)
            validated[state] = _validate_probability(
                raw_probability, field_name=f"probability for state {state}"
            )

        if not validated:
            raise ValueError("probabilities must contain at least one joint state")
        _validate_distribution_total(
            sum(validated.values()), field_name="joint integrity distribution"
        )
        object.__setattr__(self, "artifact_ids", artifact_ids)
        object.__setattr__(self, "probabilities", MappingProxyType(validated))

    def iter_states(self):
        for values, probability in self.probabilities.items():
            yield ArtifactState(self.artifact_ids, values), probability

    def state_probability(self, values: tuple[bool, ...]) -> float:
        values = tuple(values)
        if len(values) != len(self.artifact_ids):
            raise ValueError("state length must match artifact_ids")
        if any(type(value) is not bool for value in values):
            raise TypeError("state values must be bool")
        return self.probabilities.get(values, 0.0)

    def marginal_validity(self, artifact_id: str) -> float:
        try:
            index = self.artifact_ids.index(artifact_id)
        except ValueError as exc:
            raise KeyError(f"unknown artifact ID: {artifact_id}") from exc
        return sum(
            probability
            for values, probability in self.probabilities.items()
            if values[index]
        )

    def probability_all_valid(
        self, artifact_ids: tuple[str, ...] | None = None
    ) -> float:
        selected = self.artifact_ids if artifact_ids is None else tuple(artifact_ids)
        unknown = set(selected).difference(self.artifact_ids)
        if unknown:
            raise KeyError(f"unknown artifact IDs: {sorted(unknown)}")
        indices = tuple(self.artifact_ids.index(item) for item in selected)
        return sum(
            probability
            for values, probability in self.probabilities.items()
            if all(values[index] for index in indices)
        )

    def probability_of(self, predicate: Callable[[ArtifactState], bool]) -> float:
        if not callable(predicate):
            raise TypeError("predicate must be callable")
        return sum(
            probability
            for state, probability in self.iter_states()
            if predicate(state)
        )


@dataclass(frozen=True, slots=True)
class ExecutionContextState:
    """One possible shared execution condition."""

    name: str
    probability: float

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("context name must be a non-empty string")
        object.__setattr__(
            self,
            "probability",
            _validate_probability(
                self.probability, field_name=f"probability for context {self.name}"
            ),
        )


@dataclass(frozen=True, slots=True)
class SharedExecutionContext:
    """Finite distribution over shared execution conditions.

    One context is sampled per simulated execution. Multiple recomputations
    condition on the same selected context, allowing correlated outcomes.
    """

    states: tuple[ExecutionContextState, ...]

    def __post_init__(self) -> None:
        states = tuple(self.states)
        if not states:
            raise ValueError("execution context must contain at least one state")
        if any(not isinstance(item, ExecutionContextState) for item in states):
            raise TypeError("states must contain only ExecutionContextState instances")
        names = tuple(item.name for item in states)
        if len(set(names)) != len(names):
            raise ValueError("execution context state names must be unique")
        _validate_distribution_total(
            sum(item.probability for item in states),
            field_name="execution context distribution",
        )
        object.__setattr__(self, "states", states)

    def probability(self, context_name: str) -> float:
        for state in self.states:
            if state.name == context_name:
                return state.probability
        raise KeyError(f"unknown execution context state: {context_name}")

    def __iter__(self):
        return iter(self.states)
