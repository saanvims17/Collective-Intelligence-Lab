"""Synthetic episode-artifact audit-selection data for RACE M6.6.

The observable selection traces and evaluator-only simulation truth are returned
as separate objects. Only the traces and manifest belong in estimator-facing
data. The initial generator supports independent Bernoulli sampling under
uniform-random or covariate-dependent selection; it does not simulate
outcome-dependent or fixed-size sampling.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import math
import random
from typing import Tuple

from race.v2.trace_schema import (
    AuditSamplingDesign,
    AuditSelectionRecord,
    AuditSelectionRegime,
    AuditSelectionTrace,
    AuditSelectionUnit,
    ContextObservationMode,
    DatasetManifest,
    DatasetRole,
    MissingnessMechanism,
    validate_audit_selection_likelihood_eligibility,
    validate_dataset,
)


@dataclass(frozen=True, slots=True)
class AuditSelectionSimulationConfig:
    """Predeclared parameters for one reproducible synthetic dataset."""

    master_seed: int = 20261211
    group_count: int = 40
    episodes_per_group: int = 2
    artifact_ids: Tuple[str, ...] = ("A", "B", "C")
    selection_regime: AuditSelectionRegime = AuditSelectionRegime.UNIFORM_RANDOM
    uniform_inclusion_probability: float = 0.25
    selection_intercept: float = -1.5
    selection_risk_coefficient: float = 2.0
    validity_intercept: float = 1.5
    validity_risk_coefficient: float = -2.0
    group_validity_sd: float = 0.35
    sampling_frame_id: str = "synthetic_audit_frame_v1"
    source_dataset_id: str = "synthetic_operational_source_v1"
    selection_rule_id: str | None = None
    selection_rule_version: str = "1.0"
    graph_id: str = "A_to_B_to_C"
    graph_version: str = "1"
    schema_version: str = "1.0"
    start_timestamp: datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __post_init__(self) -> None:
        if isinstance(self.master_seed, bool) or not isinstance(self.master_seed, int):
            raise ValueError("master_seed must be an integer")
        for name in ("group_count", "episodes_per_group"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        artifacts = tuple(self.artifact_ids)
        if not artifacts or any(not isinstance(x, str) or not x.strip() for x in artifacts):
            raise ValueError("artifact_ids must contain non-empty strings")
        if len(set(artifacts)) != len(artifacts):
            raise ValueError("artifact_ids must be unique")
        object.__setattr__(self, "artifact_ids", artifacts)

        try:
            regime = AuditSelectionRegime(self.selection_regime)
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported audit selection regime") from exc
        if regime not in (
            AuditSelectionRegime.UNIFORM_RANDOM,
            AuditSelectionRegime.COVARIATE_DEPENDENT,
        ):
            raise ValueError(
                "the initial simulator supports uniform_random and "
                "covariate_dependent regimes only"
            )
        object.__setattr__(self, "selection_regime", regime)

        probability = self.uniform_inclusion_probability
        if (
            isinstance(probability, bool)
            or not isinstance(probability, (int, float))
            or not math.isfinite(float(probability))
            or not 0.0 < float(probability) <= 1.0
        ):
            raise ValueError("uniform_inclusion_probability must be in (0, 1]")
        object.__setattr__(self, "uniform_inclusion_probability", float(probability))

        for name in (
            "selection_intercept",
            "selection_risk_coefficient",
            "validity_intercept",
            "validity_risk_coefficient",
            "group_validity_sd",
        ):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
            ):
                raise ValueError(f"{name} must be finite")
        if self.group_validity_sd < 0.0:
            raise ValueError("group_validity_sd must be non-negative")

        for name in (
            "sampling_frame_id",
            "source_dataset_id",
            "selection_rule_version",
            "graph_id",
            "graph_version",
            "schema_version",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.selection_rule_id is not None and (
            not isinstance(self.selection_rule_id, str)
            or not self.selection_rule_id.strip()
        ):
            raise ValueError("selection_rule_id must be a non-empty string when supplied")
        if (
            not isinstance(self.start_timestamp, datetime)
            or self.start_timestamp.tzinfo is None
            or self.start_timestamp.utcoffset() is None
        ):
            raise ValueError("start_timestamp must be timezone-aware")


@dataclass(frozen=True, slots=True)
class AuditSelectionSimulationTruthRecord:
    """Evaluator-only truth for one episode-artifact unit."""

    episode_id: str
    group_id: str
    artifact_id: str
    true_validity: bool
    true_validity_probability: float
    selection_probability: float


@dataclass(frozen=True, slots=True)
class AuditSelectionSimulationTruth:
    """Evaluator-only labels and generating probabilities; never estimator input."""

    records: Tuple[AuditSelectionSimulationTruthRecord, ...]


@dataclass(frozen=True, slots=True)
class AuditSelectionSimulationResult:
    """Observed data and simulation truth kept in explicitly separate fields."""

    manifest: DatasetManifest
    traces: Tuple[AuditSelectionTrace, ...]
    truth: AuditSelectionSimulationTruth


def _stable_seed(master_seed: int, *parts: str) -> int:
    payload = "|".join((str(master_seed), *parts)).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _logistic(value: float) -> float:
    # Stable for large positive and negative linear predictors.
    if value >= 0.0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def _rng(config: AuditSelectionSimulationConfig, *parts: str) -> random.Random:
    return random.Random(_stable_seed(config.master_seed, *parts))


def generate_audit_selection_dataset(
    config: AuditSelectionSimulationConfig = AuditSelectionSimulationConfig(),
) -> AuditSelectionSimulationResult:
    """Generate complete episode-artifact sampling frames and separate truth.

    Every artifact in every generated episode appears in the observable
    AuditSelectionTrace, whether selected for gold audit or not. Selection
    probabilities are recorded at the unit level. For covariate-dependent
    selection, the sole selection covariate is generated before selection and
    recorded with timestamp/stage provenance.

    True validity is sampled from a logistic model using the pre-audit risk
    score and a shared group random effect. Covariate-dependent audit selection
    uses the risk score but not the realized validity outcome, so selection is
    conditionally independent of validity given the recorded risk score.
    """
    if not isinstance(config, AuditSelectionSimulationConfig):
        raise TypeError("config must be AuditSelectionSimulationConfig")

    group_effects = {
        f"group-{group_index:05d}": (
            _rng(config, "group-effect", f"group-{group_index:05d}").gauss(
                0.0, config.group_validity_sd
            )
            if config.group_validity_sd > 0.0
            else 0.0
        )
        for group_index in range(config.group_count)
    }

    traces = []
    truth_records = []
    episode_index = 0
    for group_index in range(config.group_count):
        group_id = f"group-{group_index:05d}"
        for _ in range(config.episodes_per_group):
            episode_id = f"episode-{episode_index:06d}"
            episode_timestamp = config.start_timestamp + timedelta(
                seconds=10 * episode_index
            )
            selection_timestamp = episode_timestamp + timedelta(seconds=1)
            records = []

            for artifact_id in config.artifact_ids:
                unit_key = (group_id, episode_id, artifact_id)
                covariate_rng = _rng(config, "covariate", *unit_key)
                validity_rng = _rng(config, "validity", *unit_key)
                selection_rng = _rng(config, "selection", *unit_key)

                risk_score = covariate_rng.random()
                validity_probability = _logistic(
                    config.validity_intercept
                    + config.validity_risk_coefficient * risk_score
                    + group_effects[group_id]
                )
                true_validity = validity_rng.random() < validity_probability

                if config.selection_regime is AuditSelectionRegime.UNIFORM_RANDOM:
                    inclusion_probability = config.uniform_inclusion_probability
                    selection_covariates = {}
                    covariates_observed_at = None
                    covariate_observation_stage = None
                    covariates_pre_audit = None
                else:
                    inclusion_probability = _logistic(
                        config.selection_intercept
                        + config.selection_risk_coefficient * risk_score
                    )
                    # Logistic probabilities are strictly between zero and one.
                    selection_covariates = {"risk_score": risk_score}
                    covariates_observed_at = episode_timestamp
                    covariate_observation_stage = "pre_audit"
                    covariates_pre_audit = True

                audit_selected = (
                    inclusion_probability == 1.0
                    or selection_rng.random() < inclusion_probability
                )
                records.append(
                    AuditSelectionRecord(
                        artifact_id=artifact_id,
                        audit_selected=audit_selected,
                        inclusion_probability=inclusion_probability,
                        selection_covariates=selection_covariates,
                        covariates_observed_at=covariates_observed_at,
                        covariate_observation_stage=covariate_observation_stage,
                        covariates_pre_audit=covariates_pre_audit,
                        selection_timestamp=selection_timestamp,
                    )
                )
                truth_records.append(
                    AuditSelectionSimulationTruthRecord(
                        episode_id=episode_id,
                        group_id=group_id,
                        artifact_id=artifact_id,
                        true_validity=true_validity,
                        true_validity_probability=validity_probability,
                        selection_probability=inclusion_probability,
                    )
                )

            traces.append(
                AuditSelectionTrace(
                    metadata=__import__(
                        "race.v2.trace_schema", fromlist=["EpisodeMetadata"]
                    ).EpisodeMetadata(
                        episode_id=episode_id,
                        group_id=group_id,
                        timestamp=episode_timestamp,
                        graph_id=config.graph_id,
                        graph_version=config.graph_version,
                        observation_schema_version=config.schema_version,
                        policy_version="synthetic_audit_selection_v1",
                        missingness_config_id="none",
                    ),
                    sampling_frame_id=config.sampling_frame_id,
                    records=tuple(records),
                )
            )
            episode_index += 1

    rule_id = config.selection_rule_id or (
        "uniform_bernoulli_v1"
        if config.selection_regime is AuditSelectionRegime.UNIFORM_RANDOM
        else "risk_score_logistic_bernoulli_v1"
    )
    manifest = DatasetManifest(
        dataset_id=f"audit-selection-{config.master_seed}",
        role=DatasetRole.AUDIT_SELECTION,
        schema_version=config.schema_version,
        graph_id=config.graph_id,
        graph_version=config.graph_version,
        episode_count=len(traces),
        independent_group_count=config.group_count,
        context_observation_mode=ContextObservationMode.LATENT,
        missingness_mechanisms=(MissingnessMechanism.NONE,),
        contains_hidden_ground_truth=False,
        source_dataset_id=config.source_dataset_id,
        provenance={
            "generator": "race.v2.audit_selection_simulator",
            "master_seed": config.master_seed,
        },
        required_artifact_ids=config.artifact_ids,
        audit_selection_regime=config.selection_regime,
        audit_selection_unit=AuditSelectionUnit.EPISODE_ARTIFACT,
        audit_sampling_design=AuditSamplingDesign.INDEPENDENT_BERNOULLI,
        sampling_frame_id=config.sampling_frame_id,
        selection_rule_id=rule_id,
        selection_rule_version=config.selection_rule_version,
    )

    trace_tuple = tuple(traces)
    validate_dataset(trace_tuple, manifest)
    validate_audit_selection_likelihood_eligibility(manifest)

    return AuditSelectionSimulationResult(
        manifest=manifest,
        traces=trace_tuple,
        truth=AuditSelectionSimulationTruth(records=tuple(truth_records)),
    )
