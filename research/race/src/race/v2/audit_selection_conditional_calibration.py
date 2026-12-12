"""Conditional repeated-sampling calibration for RACE M6.6-B.2.

Unlike the production Monte Carlo calibration, this experiment generates one
finite population per scenario and repeatedly resamples audit selection while
holding the population, covariates, outcomes, and inclusion probabilities fixed.

Simulator truth is evaluator-only. The estimator receives only resampled
selection traces, the original manifest, and selected gold-audit traces.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import math
import random

from race.v2.audit_selection_calibration import (
    AuditSelectionCalibrationScenario,
    _build_selected_gold_audits,
    _scenario_simulation_config,
    default_audit_selection_calibration_scenarios,
)
from race.v2.audit_selection_methods import compare_audit_validity_estimators
from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    generate_audit_selection_dataset,
)
from race.v2.trace_schema import StatisticalValidationError


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationConfig:
    """Configuration for fixed-frame conditional calibration."""

    master_seed: int = 20261212
    replications_per_scenario: int = 2000
    group_count: int = 200
    episodes_per_group: int = 2
    artifact_ids: tuple[str, ...] = ("A", "B", "C")

    def __post_init__(self) -> None:
        for name in (
            "master_seed",
            "replications_per_scenario",
            "group_count",
            "episodes_per_group",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")

        if self.replications_per_scenario <= 0:
            raise ValueError("replications_per_scenario must be positive")

        if self.group_count <= 0 or self.episodes_per_group <= 0:
            raise ValueError("group_count and episodes_per_group must be positive")

        artifacts = tuple(self.artifact_ids)
        if not artifacts or any(
            not isinstance(value, str) or not value.strip()
            for value in artifacts
        ):
            raise ValueError("artifact_ids must contain non-empty strings")

        if len(set(artifacts)) != len(artifacts):
            raise ValueError("artifact_ids must be unique")

        object.__setattr__(self, "artifact_ids", artifacts)


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationEstimate:
    method: str
    point_estimate: float
    standard_error: float | None
    interval_95: tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationArtifactResult:
    """One artifact's result for one conditional resampling repetition."""

    artifact_id: str
    finite_frame_target: float
    frame_units: int
    audited_units: int
    observed_selection_rate: float
    effective_sample_size: float
    estimates: tuple[ConditionalCalibrationEstimate, ...]
    model_assisted_unavailable_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationReplicationResult:
    scenario_id: str
    replication_index: int
    replication_seed: int
    selected_counts: tuple[tuple[str, int], ...]
    artifact_results: tuple[ConditionalCalibrationArtifactResult, ...]
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationScenarioResult:
    """Frozen population metadata and repeated-sampling outputs."""

    scenario_id: str
    frame_seed: int
    sampling_frame_id: str
    frame_episode_count: int
    frame_group_count: int
    artifact_ids: tuple[str, ...]
    finite_frame_targets: tuple[tuple[str, float], ...]
    inclusion_probability_ranges: tuple[
        tuple[str, float, float], ...
    ]
    replications: tuple[ConditionalCalibrationReplicationResult, ...]


@dataclass(frozen=True, slots=True)
class ConditionalCalibrationRun:
    config: ConditionalCalibrationConfig
    scenarios: tuple[AuditSelectionCalibrationScenario, ...]
    scenario_results: tuple[ConditionalCalibrationScenarioResult, ...]


def _stable_seed(*parts: object) -> int:
    """Derive a deterministic independent random seed."""
    payload = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _frozen_frame_seed(
    master_seed: int,
    scenario_id: str,
) -> int:
    return _stable_seed(master_seed, scenario_id, "frozen-frame")


def _conditional_replication_seed(
    master_seed: int,
    scenario_id: str,
    replication_index: int,
) -> int:
    return _stable_seed(
        master_seed,
        scenario_id,
        "conditional-resampling",
        replication_index,
    )


def _resample_selection(
    simulation,
    replication_seed: int,
):
    """Resample Bernoulli selection without changing any other trace fields.

    Each episode-artifact unit receives its own deterministic RNG stream.
    The original inclusion probability is retained exactly.
    """
    resampled_traces = []

    for trace in simulation.traces:
        resampled_records = []

        for record in trace.records:
            if record.inclusion_probability == 1.0:
                selected = True
            else:
                unit_seed = _stable_seed(
                    replication_seed,
                    trace.metadata.episode_id,
                    record.artifact_id,
                )
                unit_rng = random.Random(unit_seed)
                selected = (
                    unit_rng.random() < record.inclusion_probability
                )

            resampled_records.append(
                replace(record, audit_selected=selected)
            )

        resampled_traces.append(
            replace(trace, records=tuple(resampled_records))
        )

    return tuple(resampled_traces)


def _finite_frame_targets(simulation, artifact_ids):
    """Calculate evaluator-only finite-frame targets."""
    truth_by_artifact = {
        artifact_id: []
        for artifact_id in artifact_ids
    }

    for row in simulation.truth.records:
        truth_by_artifact[row.artifact_id].append(row.true_validity)

    targets = {}

    for artifact_id, values in truth_by_artifact.items():
        if not values:
            raise ValueError(
                f"frozen frame contains no truth records for {artifact_id}"
            )

        targets[artifact_id] = (
            math.fsum(float(value) for value in values) / len(values)
        )

    return targets


def _frame_probability_ranges(simulation, artifact_ids):
    """Return fixed-frame minimum and maximum inclusion probabilities."""
    ranges = []

    for artifact_id in artifact_ids:
        probabilities = [
            record.inclusion_probability
            for trace in simulation.traces
            for record in trace.records
            if record.artifact_id == artifact_id
        ]

        if not probabilities:
            raise ValueError(
                f"frozen frame contains no units for {artifact_id}"
            )

        ranges.append(
            (
                artifact_id,
                min(probabilities),
                max(probabilities),
            )
        )

    return tuple(ranges)


def _selected_counts(traces, artifact_ids):
    return tuple(
        (
            artifact_id,
            sum(
                1
                for trace in traces
                for record in trace.records
                if record.artifact_id == artifact_id
                and record.audit_selected
            ),
        )
        for artifact_id in artifact_ids
    )


def _run_conditional_replication(
    *,
    scenario_id: str,
    replication_index: int,
    replication_seed: int,
    simulation,
    artifact_ids,
) -> ConditionalCalibrationReplicationResult:
    """Run one resampling repetition against the frozen finite frame."""
    resampled_traces = _resample_selection(
        simulation,
        replication_seed,
    )

    selected_counts = _selected_counts(
        resampled_traces,
        artifact_ids,
    )

    # Replace traces only. The original manifest and evaluator-only truth
    # remain unchanged in the simulation object.
    resampled_simulation = replace(
        simulation,
        traces=resampled_traces,
    )

    # This helper constructs gold labels only for records selected in this
    # repetition. Unselected labels are never supplied to the estimator.
    gold_audits = _build_selected_gold_audits(
        resampled_simulation
    )

    try:
        comparison = compare_audit_validity_estimators(
            resampled_traces,
            simulation.manifest,
            gold_audits,
        )
    except StatisticalValidationError as exc:
        return ConditionalCalibrationReplicationResult(
            scenario_id=scenario_id,
            replication_index=replication_index,
            replication_seed=replication_seed,
            selected_counts=selected_counts,
            artifact_results=(),
            failure_reason=f"{type(exc).__name__}: {exc}",
        )

    # Access evaluator-only truth only after estimator execution.
    finite_frame_targets = _finite_frame_targets(
        simulation,
        artifact_ids,
    )

    artifact_results = []

    for estimate in comparison.estimates:
        methods = [
            estimate.unweighted,
            estimate.horvitz_thompson,
            estimate.hajek,
        ]

        if estimate.model_assisted is not None:
            methods.append(estimate.model_assisted)

        artifact_results.append(
            ConditionalCalibrationArtifactResult(
                artifact_id=estimate.artifact_id,
                finite_frame_target=finite_frame_targets[
                    estimate.artifact_id
                ],
                frame_units=estimate.frame_units,
                audited_units=estimate.audited_units,
                observed_selection_rate=estimate.observed_selection_rate,
                effective_sample_size=estimate.effective_sample_size,
                estimates=tuple(
                    ConditionalCalibrationEstimate(
                        method=method.method,
                        point_estimate=method.point_estimate,
                        standard_error=method.standard_error,
                        interval_95=method.interval_95,
                    )
                    for method in methods
                ),
                model_assisted_unavailable_reason=(
                    estimate.model_assisted_unavailable_reason
                ),
            )
        )

    return ConditionalCalibrationReplicationResult(
        scenario_id=scenario_id,
        replication_index=replication_index,
        replication_seed=replication_seed,
        selected_counts=selected_counts,
        artifact_results=tuple(artifact_results),
    )


def run_conditional_audit_selection_calibration(
    config: ConditionalCalibrationConfig = ConditionalCalibrationConfig(),
    scenarios: tuple[AuditSelectionCalibrationScenario, ...] | None = None,
) -> ConditionalCalibrationRun:
    """Run fixed-frame conditional repeated-sampling calibration.

    Exactly one finite population is generated per scenario. All subsequent
    repetitions resample only the audit-selection indicators.

    The estimator never receives simulator truth or unselected gold labels.
    """
    if not isinstance(config, ConditionalCalibrationConfig):
        raise TypeError("config must be ConditionalCalibrationConfig")

    selected_scenarios = (
        default_audit_selection_calibration_scenarios()
        if scenarios is None
        else tuple(scenarios)
    )

    if not selected_scenarios:
        raise ValueError("at least one scenario is required")

    scenario_ids = [
        scenario.scenario_id
        for scenario in selected_scenarios
    ]

    if len(set(scenario_ids)) != len(scenario_ids):
        raise ValueError("scenario identifiers must be unique")

    scenario_results = []

    for scenario in selected_scenarios:
        frame_seed = _frozen_frame_seed(
            config.master_seed,
            scenario.scenario_id,
        )

        simulation_config = _scenario_simulation_config(
            # Reuse the production scenario configuration so the frozen
            # conditional experiment uses exactly the same data-generating
            # parameters and scenario definitions.
            _as_production_config(config),
            scenario,
            frame_seed,
        )

        simulation = generate_audit_selection_dataset(
            simulation_config
        )

        replications = []

        for replication_index in range(
            config.replications_per_scenario
        ):
            replication_seed = _conditional_replication_seed(
                config.master_seed,
                scenario.scenario_id,
                replication_index,
            )

            replication = _run_conditional_replication(
                scenario_id=scenario.scenario_id,
                replication_index=replication_index,
                replication_seed=replication_seed,
                simulation=simulation,
                artifact_ids=config.artifact_ids,
            )

            replications.append(replication)

        # Compute the fixed-frame targets after all estimator calls.
        finite_frame_targets = _finite_frame_targets(
            simulation,
            config.artifact_ids,
        )

        # Compute the fixed-frame targets after all estimator calls.
        finite_frame_targets = _finite_frame_targets(
            simulation,
            config.artifact_ids,
        )

        scenario_results.append(
            ConditionalCalibrationScenarioResult(
                scenario_id=scenario.scenario_id,
                frame_seed=frame_seed,
                sampling_frame_id=simulation.manifest.sampling_frame_id,
                frame_episode_count=len(simulation.traces),
                frame_group_count=simulation.manifest.independent_group_count,
                artifact_ids=config.artifact_ids,
                finite_frame_targets=tuple(
                    (artifact_id, finite_frame_targets[artifact_id])
                    for artifact_id in config.artifact_ids
                ),
                inclusion_probability_ranges=_frame_probability_ranges(
                    simulation,
                    config.artifact_ids,
                ),
                replications=tuple(replications),
            )
        )

    return ConditionalCalibrationRun(
        config=config,
        scenarios=selected_scenarios,
        scenario_results=tuple(scenario_results),
    )


def _as_production_config(
    config: ConditionalCalibrationConfig,
):
    """Adapt conditional dimensions to the existing scenario-config helper."""
    from race.v2.audit_selection_calibration import (
        AuditSelectionCalibrationConfig,
    )

    return AuditSelectionCalibrationConfig(
        master_seed=config.master_seed,
        replications_per_scenario=config.replications_per_scenario,
        group_count=config.group_count,
        episodes_per_group=config.episodes_per_group,
        artifact_ids=config.artifact_ids,
    )
