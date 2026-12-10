"""Parameter uncertainty and rectangular ambiguity sets for RACE v2 M6.5."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from math import isfinite


PARAMETER_NAMES = (
    "q",
    "mu",
    "rho_a_healthy",
    "rho_a_degraded",
    "rho_b_healthy",
    "rho_b_degraded",
    "rho_c_healthy",
    "rho_c_degraded",
)

PARAMETER_DOMAINS = {
    "q": (0.80, 0.90),
    "mu": (0.0, 1.0),
    "rho_a_healthy": (0.0, 1.0),
    "rho_a_degraded": (0.0, 1.0),
    "rho_b_healthy": (0.0, 1.0),
    "rho_b_degraded": (0.0, 1.0),
    "rho_c_healthy": (0.0, 1.0),
    "rho_c_degraded": (0.0, 1.0),
}

PARAMETER_RADII = {
    "q": 0.02,
    "mu": 0.03,
    "rho_a_healthy": 0.01,
    "rho_b_healthy": 0.01,
    "rho_c_healthy": 0.01,
    "rho_a_degraded": 0.05,
    "rho_b_degraded": 0.05,
    "rho_c_degraded": 0.05,
}


def _validate_finite_number(value: float, *, field_name: str) -> float:
    """Reject booleans, non-numeric values, NaN, and infinity."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be a real number.")

    result = float(value)
    if not isfinite(result):
        raise ValueError(f"{field_name} must be finite.")
    return result


@dataclass(frozen=True, slots=True)
class RobustParameterPoint:
    """One point in the eight-dimensional M6.5 parameter space."""

    q: float
    mu: float
    rho_a_healthy: float
    rho_a_degraded: float
    rho_b_healthy: float
    rho_b_degraded: float
    rho_c_healthy: float
    rho_c_degraded: float

    def __post_init__(self) -> None:
        for name in PARAMETER_NAMES:
            value = _validate_finite_number(
                getattr(self, name),
                field_name=name,
            )
            lower, upper = PARAMETER_DOMAINS[name]
            if not lower <= value <= upper:
                raise ValueError(
                    f"{name} must be in [{lower}, {upper}], got {value}."
                )
            object.__setattr__(self, name, value)

    def as_mapping(self) -> dict[str, float]:
        """Return parameters in the canonical M6.5 order."""
        return {name: getattr(self, name) for name in PARAMETER_NAMES}

    @classmethod
    def from_mapping(
        cls,
        values: dict[str, float],
    ) -> RobustParameterPoint:
        """Construct a parameter point from named values."""
        missing = set(PARAMETER_NAMES) - set(values)
        unexpected = set(values) - set(PARAMETER_NAMES)
        if missing:
            raise ValueError(f"Missing parameters: {sorted(missing)}")
        if unexpected:
            raise ValueError(f"Unexpected parameters: {sorted(unexpected)}")
        return cls(**{name: values[name] for name in PARAMETER_NAMES})


@dataclass(frozen=True, slots=True)
class ParameterInterval:
    """Closed interval for one uncertain scalar parameter."""

    lower: float
    upper: float

    def __post_init__(self) -> None:
        lower = _validate_finite_number(
            self.lower, field_name="interval lower"
        )
        upper = _validate_finite_number(
            self.upper, field_name="interval upper"
        )
        if lower > upper:
            raise ValueError("Interval lower bound exceeds upper bound.")
        object.__setattr__(self, "lower", lower)
        object.__setattr__(self, "upper", upper)


@dataclass(frozen=True, slots=True)
class RectangularAmbiguitySet:
    """Compact rectangular ambiguity set over the eight M6.5 parameters."""

    intervals: tuple[ParameterInterval, ...]

    def __post_init__(self) -> None:
        if len(self.intervals) != len(PARAMETER_NAMES):
            raise ValueError(
                f"Expected {len(PARAMETER_NAMES)} intervals, "
                f"received {len(self.intervals)}."
            )

        for name, interval in zip(PARAMETER_NAMES, self.intervals):
            if not isinstance(interval, ParameterInterval):
                raise TypeError(
                    f"Interval for {name} must be ParameterInterval."
                )
            domain_lower, domain_upper = PARAMETER_DOMAINS[name]
            if not (
                domain_lower <= interval.lower
                <= interval.upper <= domain_upper
            ):
                raise ValueError(
                    f"Interval for {name} lies outside its parameter domain."
                )

    def interval(self, parameter_name: str) -> ParameterInterval:
        """Return the interval for a named parameter."""
        try:
            index = PARAMETER_NAMES.index(parameter_name)
        except ValueError as exc:
            raise KeyError(parameter_name) from exc
        return self.intervals[index]

    @property
    def vertex_count(self) -> int:
        """Number of unique vertices of this rectangular set."""
        count = 1
        for interval in self.intervals:
            count *= 1 if interval.lower == interval.upper else 2
        return count

    def vertices(self) -> tuple[RobustParameterPoint, ...]:
        """Enumerate every unique corner of the rectangular set."""
        endpoint_choices = [
            (interval.lower,)
            if interval.lower == interval.upper
            else (interval.lower, interval.upper)
            for interval in self.intervals
        ]
        return tuple(
            RobustParameterPoint(*values)
            for values in product(*endpoint_choices)
        )


def build_ambiguity_set(
    estimate: RobustParameterPoint,
    *,
    width_multiplier: float = 1.0,
) -> RectangularAmbiguitySet:
    """Construct the M6.5 rectangular set around a parameter estimate.

    Each interval is clipped to its parameter's valid domain.
    """
    if not isinstance(estimate, RobustParameterPoint):
        raise TypeError("estimate must be a RobustParameterPoint.")

    width = _validate_finite_number(
        width_multiplier,
        field_name="width_multiplier",
    )
    if width <= 0:
        raise ValueError("width_multiplier must be positive.")

    intervals = []
    for name in PARAMETER_NAMES:
        center = getattr(estimate, name)
        radius = PARAMETER_RADII[name] * width
        domain_lower, domain_upper = PARAMETER_DOMAINS[name]
        lower = max(domain_lower, center - radius)
        upper = min(domain_upper, center + radius)
        intervals.append(ParameterInterval(lower, upper))

    return RectangularAmbiguitySet(tuple(intervals))
