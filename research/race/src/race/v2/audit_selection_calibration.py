"""Repeated Monte Carlo calibration runner for RACE M6.6-B.2.

The runner keeps simulator truth on the evaluator side: only observed selection
traces, their manifest, and selected gold-audit traces are passed to estimators.
This module records replication-level results; aggregate calibration metrics and
machine-readable report export are added in the subsequent B.2.4 step.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from typing import Mapping

from race.v2.audit_selection_methods import compare_audit_validity_estimators
from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    generate_audit_selection_dataset,
)
from race.v2.trace_schema import (
    AuditArtifactRecord,
    StatisticalValidationError,
    AuditSelectionRegime,
    IntegrityAuditTrace,
    IntegrityLabelSource,
)


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationScenario:
    """One frozen audit-selection condition from the B.2 design."""

    scenario_id: str
    regime: AuditSelectionRegime
    uniform_probability: float | None = None
    selection_intercept: float | None = None
    selection_slope: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.scenario_id, str) or not self.scenario_id.strip():
            raise ValueError("scenario_id must be a non-empty string")
        try:
            regime = AuditSelectionRegime(self.regime)
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported audit selection regime") from exc
        object.__setattr__(self, "regime", regime)
        if regime is AuditSelectionRegime.UNIFORM_RANDOM:
            value = self.uniform_probability
            if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0.0 < float(value) <= 1.0:
                raise ValueError("uniform scenarios require uniform_probability in (0, 1]")
            if self.selection_intercept is not None or self.selection_slope is not None:
                raise ValueError("uniform scenarios cannot declare covariate selection parameters")
        else:
            if self.uniform_probability is not None:
                raise ValueError("covariate-dependent scenarios cannot declare uniform_probability")
            for name in ("selection_intercept", "selection_slope"):
                value = getattr(self, name)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    raise ValueError(f"covariate-dependent scenarios require finite {name}")


def default_audit_selection_calibration_scenarios() -> tuple[AuditSelectionCalibrationScenario, ...]:
    """Return the seven predeclared scenarios in their design-document order."""
    return (
        AuditSelectionCalibrationScenario("U10", AuditSelectionRegime.UNIFORM_RANDOM, uniform_probability=0.10),
        AuditSelectionCalibrationScenario("U25", AuditSelectionRegime.UNIFORM_RANDOM, uniform_probability=0.25),
        AuditSelectionCalibrationScenario("U50", AuditSelectionRegime.UNIFORM_RANDOM, uniform_probability=0.50),
        AuditSelectionCalibrationScenario("COV1", AuditSelectionRegime.COVARIATE_DEPENDENT, selection_intercept=-0.3, selection_slope=1.0),
        AuditSelectionCalibrationScenario("COV2", AuditSelectionRegime.COVARIATE_DEPENDENT, selection_intercept=-1.5, selection_slope=3.0),
        AuditSelectionCalibrationScenario("POS1", AuditSelectionRegime.COVARIATE_DEPENDENT, selection_intercept=-4.0, selection_slope=8.0),
        AuditSelectionCalibrationScenario("POS2", AuditSelectionRegime.COVARIATE_DEPENDENT, selection_intercept=-5.0, selection_slope=10.0),
    )


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationConfig:
    """Run configuration; defaults are the frozen production calibration size."""

    master_seed: int = 20261211
    replications_per_scenario: int = 500
    group_count: int = 200
    episodes_per_group: int = 2
    artifact_ids: tuple[str, ...] = ("A", "B", "C")

    def __post_init__(self) -> None:
        for name in ("master_seed", "replications_per_scenario", "group_count", "episodes_per_group"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.replications_per_scenario <= 0:
            raise ValueError("replications_per_scenario must be positive")
        if self.group_count <= 0 or self.episodes_per_group <= 0:
            raise ValueError("group_count and episodes_per_group must be positive")
        artifacts = tuple(self.artifact_ids)
        if not artifacts or any(not isinstance(x, str) or not x.strip() for x in artifacts):
            raise ValueError("artifact_ids must contain non-empty strings")
        if len(set(artifacts)) != len(artifacts):
            raise ValueError("artifact_ids must be unique")
        object.__setattr__(self, "artifact_ids", artifacts)


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationEstimate:
    method: str
    point_estimate: float
    standard_error: float | None
    interval_95: tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationArtifactResult:
    """One artifact's estimator outputs and evaluator-only targets."""

    artifact_id: str
    finite_frame_target: float
    generator_oracle_target: float
    frame_units: int
    audited_units: int
    observed_selection_rate: float
    effective_sample_size: float
    inclusion_probability_min: float
    inclusion_probability_p01: float
    inclusion_probability_median: float
    inclusion_probability_mean: float
    inclusion_probability_max: float
    maximum_inverse_weight: float
    fraction_inclusion_below_001: float
    estimates: tuple[AuditSelectionCalibrationEstimate, ...]
    model_assisted_unavailable_reason: str | None


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationReplicationResult:
    scenario_id: str
    replication_index: int
    replication_seed: int
    artifact_results: tuple[AuditSelectionCalibrationArtifactResult, ...]
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AuditSelectionCalibrationRun:
    """Raw, replication-level calibration output before B.2.4 aggregation."""

    config: AuditSelectionCalibrationConfig
    scenarios: tuple[AuditSelectionCalibrationScenario, ...]
    validity_intercept: float
    validity_risk_coefficient: float
    group_validity_sd: float
    replications: tuple[AuditSelectionCalibrationReplicationResult, ...]


def _replication_seed(master_seed: int, scenario_id: str, replication_index: int) -> int:
    payload = f"{master_seed}|{scenario_id}|{replication_index}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _quantile(values: list[float], probability: float) -> float:
    """Linear-interpolated sample quantile with deterministic ordering."""
    if not values:
        raise ValueError("quantile requires at least one value")
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] + fraction * (ordered[upper] - ordered[lower])


def _build_selected_gold_audits(simulation) -> tuple[IntegrityAuditTrace, ...]:
    """Join truth to selected units only to construct evaluator gold-audit input."""
    truth_by_key = {
        (row.episode_id, row.artifact_id): row.true_validity
        for row in simulation.truth.records
    }
    audits = []
    for trace in simulation.traces:
        selected_records = []
        for record in trace.records:
            if record.audit_selected:
                selected_records.append(
                    AuditArtifactRecord(
                        artifact_id=record.artifact_id,
                        ordinary_label=None,
                        gold_label=truth_by_key[(trace.metadata.episode_id, record.artifact_id)],
                        verifier_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
                        audit_selected=True,
                    )
                )
        if selected_records:
            audits.append(
                IntegrityAuditTrace(
                    metadata=trace.metadata,
                    records=tuple(selected_records),
                    audit_protocol_id="synthetic_gold_audit_v1",
                )
            )
    return tuple(audits)


def _scenario_simulation_config(
    config: AuditSelectionCalibrationConfig,
    scenario: AuditSelectionCalibrationScenario,
    seed: int,
) -> AuditSelectionSimulationConfig:
    kwargs = {
        "master_seed": seed,
        "group_count": config.group_count,
        "episodes_per_group": config.episodes_per_group,
        "artifact_ids": config.artifact_ids,
        "selection_regime": scenario.regime,
        "validity_intercept": 1.5,
        "validity_risk_coefficient": -2.0,
        "group_validity_sd": 0.35,
        "sampling_frame_id": f"m66_b2_{scenario.scenario_id}_frame_v1",
        "source_dataset_id": f"m66_b2_{scenario.scenario_id}_source_v1",
        "selection_rule_id": f"m66_b2_{scenario.scenario_id}_selection_v1",
    }
    if scenario.regime is AuditSelectionRegime.UNIFORM_RANDOM:
        kwargs["uniform_inclusion_probability"] = scenario.uniform_probability
    else:
        kwargs["selection_intercept"] = scenario.selection_intercept
        kwargs["selection_risk_coefficient"] = scenario.selection_slope
    return AuditSelectionSimulationConfig(**kwargs)


def run_audit_selection_calibration(
    config: AuditSelectionCalibrationConfig = AuditSelectionCalibrationConfig(),
    scenarios: tuple[AuditSelectionCalibrationScenario, ...] | None = None,
) -> AuditSelectionCalibrationRun:
    """Run the predeclared scenario matrix and retain every replication outcome.

    The estimator call receives no simulator truth. Truth is used only after
    estimation to calculate the finite-frame and generator-oracle targets.
    A failed replication is retained with an explicit failure reason.
    """
    if not isinstance(config, AuditSelectionCalibrationConfig):
        raise TypeError("config must be AuditSelectionCalibrationConfig")
    selected_scenarios = (
        default_audit_selection_calibration_scenarios()
        if scenarios is None
        else tuple(scenarios)
    )
    if not selected_scenarios:
        raise ValueError("at least one calibration scenario is required")
    scenario_ids = [scenario.scenario_id for scenario in selected_scenarios]
    if len(set(scenario_ids)) != len(scenario_ids):
        raise ValueError("scenario identifiers must be unique")

    replications = []
    for scenario in selected_scenarios:
        for replication_index in range(config.replications_per_scenario):
            seed = _replication_seed(config.master_seed, scenario.scenario_id, replication_index)
            simulation = generate_audit_selection_dataset(
                _scenario_simulation_config(config, scenario, seed)
            )
            gold_audits = _build_selected_gold_audits(simulation)

            try:
                comparison = compare_audit_validity_estimators(
                    simulation.traces,
                    simulation.manifest,
                    gold_audits,
                )
            except StatisticalValidationError as exc:
                # Preserve a statistically unusable replication rather than dropping it.
                replications.append(
                    AuditSelectionCalibrationReplicationResult(
                        scenario_id=scenario.scenario_id,
                        replication_index=replication_index,
                        replication_seed=seed,
                        artifact_results=(),
                        failure_reason=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue

            truth_by_artifact: dict[str, list] = {
                artifact_id: [] for artifact_id in config.artifact_ids
            }
            for truth_row in simulation.truth.records:
                truth_by_artifact[truth_row.artifact_id].append(truth_row)

            artifact_results = []
            for estimate in comparison.estimates:
                truth_rows = truth_by_artifact[estimate.artifact_id]
                frame_count = len(truth_rows)
                finite_target = math.fsum(float(row.true_validity) for row in truth_rows) / frame_count
                oracle_target = math.fsum(
                    row.true_validity_probability for row in truth_rows
                ) / frame_count
                frame_probabilities = [
                    record.inclusion_probability
                    for trace in simulation.traces
                    for record in trace.records
                    if record.artifact_id == estimate.artifact_id
                ]
                inverse_weights = [
                    1.0 / record.inclusion_probability
                    for trace in simulation.traces
                    for record in trace.records
                    if record.artifact_id == estimate.artifact_id and record.audit_selected
                ]
                methods = [
                    estimate.unweighted,
                    estimate.horvitz_thompson,
                    estimate.hajek,
                ]
                if estimate.model_assisted is not None:
                    methods.append(estimate.model_assisted)
                artifact_results.append(
                    AuditSelectionCalibrationArtifactResult(
                        artifact_id=estimate.artifact_id,
                        finite_frame_target=finite_target,
                        generator_oracle_target=oracle_target,
                        frame_units=estimate.frame_units,
                        audited_units=estimate.audited_units,
                        observed_selection_rate=estimate.observed_selection_rate,
                        effective_sample_size=estimate.effective_sample_size,
                        inclusion_probability_min=min(frame_probabilities),
                        inclusion_probability_p01=_quantile(frame_probabilities, 0.01),
                        inclusion_probability_median=_quantile(frame_probabilities, 0.50),
                        inclusion_probability_mean=math.fsum(frame_probabilities) / len(frame_probabilities),
                        inclusion_probability_max=max(frame_probabilities),
                        maximum_inverse_weight=max(inverse_weights),
                        fraction_inclusion_below_001=sum(p < 0.01 for p in frame_probabilities) / len(frame_probabilities),
                        estimates=tuple(
                            AuditSelectionCalibrationEstimate(
                                method=method.method,
                                point_estimate=method.point_estimate,
                                standard_error=method.standard_error,
                                interval_95=method.interval_95,
                            )
                            for method in methods
                        ),
                        model_assisted_unavailable_reason=estimate.model_assisted_unavailable_reason,
                    )
                )
            replications.append(
                AuditSelectionCalibrationReplicationResult(
                    scenario_id=scenario.scenario_id,
                    replication_index=replication_index,
                    replication_seed=seed,
                    artifact_results=tuple(artifact_results),
                )
            )

    return AuditSelectionCalibrationRun(
        config=config,
        scenarios=selected_scenarios,
        validity_intercept=1.5,
        validity_risk_coefficient=-2.0,
        group_validity_sd=0.35,
        replications=tuple(replications),
    )
