"""Immutable observed-trace schema and dataset validation for RACE M6.6.

Only estimator-visible observations belong in these records. Synthetic latent
truth must be stored separately and must never be embedded in an OperationalTrace,
CalibrationTrace, or IntegrityAuditTrace.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import math
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from race.v2.transition_engine import RecoveryAction


class TraceValidationError(ValueError):
    """Base class for trace and dataset validation failures."""


class StructuralValidationError(TraceValidationError):
    """A record is malformed or violates the declared schema."""


class SemanticValidationError(TraceValidationError):
    """A record is structurally valid but contradicts execution semantics."""


class StatisticalValidationError(TraceValidationError):
    """A dataset cannot support the declared statistical use."""


class ProvenanceValidationError(TraceValidationError):
    """A record lacks required provenance or leakage controls."""


def _nonempty(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StructuralValidationError(f"{name} must be a non-empty string")
    return value


def _probability(value: float | None, name: str, *, optional: bool = False) -> float | None:
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StructuralValidationError(f"{name} must be a probability")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise StructuralValidationError(f"{name} must be finite and between 0 and 1")
    return result


def _binary(value: bool | None, name: str, *, optional: bool = False) -> bool | None:
    if value is None and optional:
        return None
    if type(value) is not bool:
        raise StructuralValidationError(f"{name} must be bool")
    return value


def _timestamp(value: datetime, name: str = "timestamp") -> datetime:
    if not isinstance(value, datetime):
        raise StructuralValidationError(f"{name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise StructuralValidationError(f"{name} must be timezone-aware")
    return value


def _freeze_value(value: Any, name: str) -> Any:
    """Recursively freeze JSON-like values used in estimator-visible metadata."""
    if isinstance(value, Mapping):
        frozen_items: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise StructuralValidationError(f"{name} mapping keys must be strings")
            frozen_items[key] = _freeze_value(item, f"{name}.{key}")
        return MappingProxyType(frozen_items)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(item, f"{name}[]") for item in value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise StructuralValidationError(
                f"{name} must not contain NaN or infinite numbers"
            )
        return value
    if value is None or isinstance(value, (str, bool, int)):
        return value
    raise StructuralValidationError(
        f"{name} contains unsupported mutable or non-JSON value type: {type(value).__name__}"
    )


def _freeze_mapping(value: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise StructuralValidationError(f"{name} must be a mapping")
    return _freeze_value(value, name)


class DatasetRole(str, Enum):
    OPERATIONAL = "operational"
    CALIBRATION = "calibration"
    INTEGRITY_AUDIT = "integrity_audit"
    AUDIT_SELECTION = "audit_selection"


class MissingnessMechanism(str, Enum):
    NONE = "none"
    MCAR = "mcar"
    MAR = "mar"
    MNAR = "mnar"
    UNKNOWN = "unknown"


class ContextObservationMode(str, Enum):
    DIRECT = "direct"
    NOISY_TELEMETRY = "noisy_telemetry"
    LATENT = "latent"
    PARTIAL_LABELS = "partial_labels"


class IntegrityLabelSource(str, Enum):
    STANDARD_VERIFIER = "standard_verifier"
    GOLD_STANDARD_AUDIT = "gold_standard_audit"
    EXTERNAL_VALIDATION = "external_validation"


class ActionAssignmentRegime(str, Enum):
    RANDOMIZED = "randomized"
    HISTORICAL_POLICY = "historical_policy"


class AuditSelectionRegime(str, Enum):
    UNIFORM_RANDOM = "uniform_random"
    COVARIATE_DEPENDENT = "covariate_dependent"
    OUTCOME_DEPENDENT = "outcome_dependent"


class AuditSamplingDesign(str, Enum):
    """Sampling mechanism; distinct from the variables driving selection."""

    INDEPENDENT_BERNOULLI = "independent_bernoulli"
    FIXED_SIZE_WITHOUT_REPLACEMENT = "fixed_size_without_replacement"
    OTHER_DEPENDENT_DESIGN = "other_dependent_design"


class AuditSelectionUnit(str, Enum):
    EPISODE_ARTIFACT = "episode_artifact"


def _validate_context_observation(
    mode: ContextObservationMode,
    label: str | None,
    telemetry: Mapping[str, Any],
    telemetry_observed: bool,
) -> None:
    if label is not None:
        _nonempty(label, "observed_context_label")
    if not telemetry_observed and telemetry:
        raise SemanticValidationError(
            "unobserved telemetry must not contain telemetry values"
        )
    if mode is ContextObservationMode.DIRECT and label is None:
        raise SemanticValidationError("direct context mode requires a context label")
    if mode is ContextObservationMode.NOISY_TELEMETRY:
        if label is not None:
            raise SemanticValidationError(
                "noisy telemetry mode cannot expose a direct context label"
            )
        if not telemetry_observed or not telemetry:
            raise SemanticValidationError(
                "noisy telemetry mode requires observed telemetry"
            )
    if mode is ContextObservationMode.LATENT:
        if label is not None:
            raise SemanticValidationError(
                "latent context mode cannot expose a context label"
            )
        if telemetry_observed or telemetry:
            raise SemanticValidationError(
                "latent context mode cannot include observed telemetry"
            )
    # PARTIAL_LABELS intentionally permits either a label (selected episode)
    # or None (unlabelled episode).


@dataclass(frozen=True, slots=True)
class EpisodeMetadata:
    episode_id: str
    group_id: str
    timestamp: datetime
    graph_id: str
    graph_version: str
    observation_schema_version: str
    policy_version: str
    missingness_config_id: str

    def __post_init__(self) -> None:
        for name in ("episode_id", "group_id", "graph_id", "graph_version",
                     "observation_schema_version", "policy_version",
                     "missingness_config_id"):
            _nonempty(getattr(self, name), name)
        _timestamp(self.timestamp)


@dataclass(frozen=True, slots=True)
class ArtifactObservation:
    artifact_id: str
    initial_verification: bool | None
    verification_source: IntegrityLabelSource
    gold_label: bool | None = None
    gold_audit_selected: bool = False
    gold_audit_protocol_id: str | None = None
    action: RecoveryAction | None = RecoveryAction.PRESERVE
    action_assigned: bool = True
    action_assignment_probability: float | None = None
    eligibility_evaluated: bool = True
    eligible: bool = False
    attempted: bool = False
    completed: bool = False
    outcome_verified: bool = False
    recompute_outcome: bool | None = None
    outcome_observed: bool = False
    independently_verified: bool = False
    missingness_mechanism: MissingnessMechanism = MissingnessMechanism.NONE
    audit_eligible: bool | None = None

    def __post_init__(self) -> None:
        _nonempty(self.artifact_id, "artifact_id")
        try:
            object.__setattr__(self, "verification_source",
                               IntegrityLabelSource(self.verification_source))
            if self.action is not None:
                object.__setattr__(self, "action", RecoveryAction(self.action))
            object.__setattr__(self, "missingness_mechanism",
                               MissingnessMechanism(self.missingness_mechanism))
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid artifact observation enum value") from exc
        _binary(self.initial_verification, "initial_verification", optional=True)
        _binary(self.gold_label, "gold_label", optional=True)
        if self.verification_source is IntegrityLabelSource.GOLD_STANDARD_AUDIT:
            raise ProvenanceValidationError(
                "gold-standard labels must be recorded separately in gold_label, "
                "not as the ordinary initial_verification source"
            )
        for name in ("gold_audit_selected", "action_assigned",
                     "eligibility_evaluated", "eligible", "attempted", "completed",
                     "outcome_verified", "outcome_observed", "independently_verified"):
            _binary(getattr(self, name), name)
        _binary(self.recompute_outcome, "recompute_outcome", optional=True)
        _binary(self.audit_eligible, "audit_eligible", optional=True)
        _probability(self.action_assignment_probability,
                     "action_assignment_probability", optional=True)
        if self.gold_audit_selected != (self.gold_label is not None):
            raise SemanticValidationError(
                "gold_audit_selected must agree with presence of gold_label"
            )
        if self.gold_audit_selected and self.audit_eligible is False:
            raise SemanticValidationError(
                "an audit-selected artifact must be audit-eligible"
            )
        if self.gold_audit_selected:
            _nonempty(self.gold_audit_protocol_id, "gold_audit_protocol_id")
        elif self.gold_audit_protocol_id is not None:
            raise SemanticValidationError(
                "gold_audit_protocol_id requires a selected gold-standard audit"
            )
        if self.action_assigned and self.action is None:
            raise StructuralValidationError("an assigned action must have an action value")
        if not self.action_assigned and self.action is not None:
            raise SemanticValidationError("an unassigned action must have action=None")
        if not self.action_assigned and self.action_assignment_probability is not None:
            raise SemanticValidationError(
                "an unassigned action cannot have an action assignment probability"
            )
        if not self.eligibility_evaluated and self.eligible:
            raise SemanticValidationError(
                "eligible requires prerequisite eligibility to have been evaluated"
            )
        if not self.eligibility_evaluated and (
            self.attempted or self.completed or self.outcome_verified
            or self.outcome_observed or self.recompute_outcome is not None
        ):
            raise SemanticValidationError(
                "execution outcomes cannot exist before eligibility is evaluated"
            )
        if self.action is RecoveryAction.PRESERVE and self.attempted:
            raise SemanticValidationError("PRESERVE actions cannot be attempted")
        if self.attempted and not self.eligible:
            raise SemanticValidationError("attempted implies eligible")
        if self.completed and not self.attempted:
            raise SemanticValidationError("completed implies attempted")
        if self.outcome_verified and not self.completed:
            raise SemanticValidationError("outcome_verified implies completed")
        if self.independently_verified and not self.outcome_verified:
            raise SemanticValidationError(
                "independently_verified implies outcome_verified"
            )
        if self.outcome_observed and not self.attempted:
            raise SemanticValidationError(
                "outcome_observed requires an attempted operation"
            )
        if self.outcome_observed:
            if self.attempted and self.recompute_outcome is None:
                raise SemanticValidationError(
                    "an observed attempted outcome must contain recompute_outcome"
                )
            if not self.attempted and self.recompute_outcome is not None:
                raise SemanticValidationError(
                    "an unattempted operation cannot contain recompute_outcome"
                )
        elif self.recompute_outcome is not None:
            raise SemanticValidationError(
                "missing outcomes must use recompute_outcome=None"
            )
        if not self.attempted and self.outcome_observed is False:
            # Outcome absence is not itself missingness if no attempt occurred.
            if self.recompute_outcome is not None:
                raise SemanticValidationError("unattempted outcome must be None")
        if self.missingness_mechanism is MissingnessMechanism.NONE and (
            self.attempted and self.completed and not self.outcome_observed
        ):
            raise SemanticValidationError(
                "an attempted but unobserved outcome requires a missingness mechanism"
            )


@dataclass(frozen=True, slots=True)
class RecoveryActionRecord:
    policy_id: str
    assignment_probabilities_recorded: bool
    decision_inputs: Mapping[str, Any] = field(default_factory=dict)
    assignment_regime: ActionAssignmentRegime = ActionAssignmentRegime.RANDOMIZED

    def __post_init__(self) -> None:
        _nonempty(self.policy_id, "policy_id")
        _binary(self.assignment_probabilities_recorded,
                "assignment_probabilities_recorded")
        try:
            object.__setattr__(
                self, "assignment_regime",
                ActionAssignmentRegime(self.assignment_regime),
            )
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid assignment_regime") from exc
        if (self.assignment_regime is ActionAssignmentRegime.RANDOMIZED
                and not self.assignment_probabilities_recorded):
            raise ProvenanceValidationError(
                "randomized assignment requires recorded known action probabilities"
            )
        object.__setattr__(self, "decision_inputs",
                           _freeze_mapping(self.decision_inputs, "decision_inputs"))


@dataclass(frozen=True, slots=True)
class OperationalTrace:
    metadata: EpisodeMetadata
    telemetry: Mapping[str, Any]
    telemetry_observed: bool
    context_observation_mode: ContextObservationMode
    observed_context_label: str | None
    artifacts: tuple[ArtifactObservation, ...]
    action_policy: RecoveryActionRecord

    def __post_init__(self) -> None:
        if not isinstance(self.metadata, EpisodeMetadata):
            raise StructuralValidationError("metadata must be EpisodeMetadata")
        if not isinstance(self.action_policy, RecoveryActionRecord):
            raise StructuralValidationError("action_policy must be RecoveryActionRecord")
        object.__setattr__(self, "telemetry",
                           _freeze_mapping(self.telemetry, "telemetry"))
        _binary(self.telemetry_observed, "telemetry_observed")
        try:
            object.__setattr__(self, "context_observation_mode",
                               ContextObservationMode(self.context_observation_mode))
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid context_observation_mode") from exc
        _validate_context_observation(
            self.context_observation_mode,
            self.observed_context_label,
            self.telemetry,
            self.telemetry_observed,
        )
        artifacts = tuple(self.artifacts)
        if not artifacts or any(not isinstance(x, ArtifactObservation) for x in artifacts):
            raise StructuralValidationError("artifacts must contain ArtifactObservation records")
        ids = tuple(x.artifact_id for x in artifacts)
        if len(set(ids)) != len(ids):
            raise StructuralValidationError("artifact IDs must be unique within an episode")
        object.__setattr__(self, "artifacts", artifacts)


@dataclass(frozen=True, slots=True)
class CalibrationTrace:
    """One episode-level calibration fixture with jointly grouped observations."""

    metadata: EpisodeMetadata
    context_observation_mode: ContextObservationMode
    observed_context_label: str | None
    artifacts: tuple[ArtifactObservation, ...]
    action_policy: RecoveryActionRecord
    calibration_fixture_id: str
    telemetry: Mapping[str, Any] = field(default_factory=dict)
    telemetry_observed: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.metadata, EpisodeMetadata):
            raise StructuralValidationError("metadata must be EpisodeMetadata")
        if not isinstance(self.action_policy, RecoveryActionRecord):
            raise StructuralValidationError("action_policy must be RecoveryActionRecord")
        _nonempty(self.calibration_fixture_id, "calibration_fixture_id")
        artifacts = tuple(self.artifacts)
        if not artifacts or any(not isinstance(x, ArtifactObservation) for x in artifacts):
            raise StructuralValidationError(
                "artifacts must contain ArtifactObservation records"
            )
        if len({x.artifact_id for x in artifacts}) != len(artifacts):
            raise StructuralValidationError("calibration artifact IDs must be unique")
        object.__setattr__(self, "artifacts", artifacts)
        try:
            object.__setattr__(self, "context_observation_mode",
                               ContextObservationMode(self.context_observation_mode))
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid context_observation_mode") from exc
        object.__setattr__(self, "telemetry",
                           _freeze_mapping(self.telemetry, "telemetry"))
        _binary(self.telemetry_observed, "telemetry_observed")
        _validate_context_observation(
            self.context_observation_mode,
            self.observed_context_label,
            self.telemetry,
            self.telemetry_observed,
        )

@dataclass(frozen=True, slots=True)
class AuditArtifactRecord:
    artifact_id: str
    ordinary_label: bool | None
    gold_label: bool
    verifier_source: IntegrityLabelSource
    audit_selected: bool

    def __post_init__(self) -> None:
        _nonempty(self.artifact_id, "artifact_id")
        _binary(self.ordinary_label, "ordinary_label", optional=True)
        _binary(self.gold_label, "gold_label")
        _binary(self.audit_selected, "audit_selected")
        try:
            object.__setattr__(self, "verifier_source",
                               IntegrityLabelSource(self.verifier_source))
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid verifier_source") from exc
        if not self.audit_selected:
            raise SemanticValidationError("audit record must have audit_selected=True")
        if self.verifier_source is not IntegrityLabelSource.GOLD_STANDARD_AUDIT:
            raise ProvenanceValidationError(
                "gold label requires GOLD_STANDARD_AUDIT provenance"
            )


@dataclass(frozen=True, slots=True)
class IntegrityAuditTrace:
    metadata: EpisodeMetadata
    records: tuple[AuditArtifactRecord, ...]
    audit_protocol_id: str
    # Legacy episode-level field retained for backwards compatibility only.
    # M6.6 selection inference must use per-unit AuditSelectionRecord probabilities.
    audit_selection_probability: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.metadata, EpisodeMetadata):
            raise StructuralValidationError("metadata must be EpisodeMetadata")
        _nonempty(self.audit_protocol_id, "audit_protocol_id")
        records = tuple(self.records)
        if not records or any(not isinstance(x, AuditArtifactRecord) for x in records):
            raise StructuralValidationError("records must contain AuditArtifactRecord values")
        if len({x.artifact_id for x in records}) != len(records):
            raise StructuralValidationError("audit artifact IDs must be unique")
        object.__setattr__(self, "records", records)
        _probability(self.audit_selection_probability,
                     "audit_selection_probability", optional=True)


@dataclass(frozen=True, slots=True)
class AuditSelectionRecord:
    """Selection information for one eligible episode-artifact unit."""

    artifact_id: str
    audit_selected: bool
    inclusion_probability: float
    selection_covariates: Mapping[str, Any] = field(default_factory=dict)
    covariates_observed_at: datetime | None = None
    covariate_observation_stage: str | None = None
    covariates_pre_audit: bool | None = None
    selection_timestamp: datetime | None = None

    def __post_init__(self) -> None:
        _nonempty(self.artifact_id, "artifact_id")
        _binary(self.audit_selected, "audit_selected")

        probability = _probability(
            self.inclusion_probability, "inclusion_probability"
        )
        if probability <= 0.0:
            raise StatisticalValidationError(
                "inclusion_probability must be greater than zero"
            )
        object.__setattr__(self, "inclusion_probability", probability)
        if probability == 1.0 and not self.audit_selected:
            raise StatisticalValidationError(
                "an inclusion probability of 1 requires audit_selected=True"
            )

        if self.covariates_observed_at is not None:
            _timestamp(self.covariates_observed_at, "covariates_observed_at")
        if self.selection_timestamp is not None:
            _timestamp(self.selection_timestamp, "selection_timestamp")
        if self.covariate_observation_stage is not None:
            _nonempty(self.covariate_observation_stage, "covariate_observation_stage")
        _binary(self.covariates_pre_audit, "covariates_pre_audit", optional=True)

        object.__setattr__(
            self,
            "selection_covariates",
            _freeze_mapping(self.selection_covariates, "selection_covariates"),
        )


@dataclass(frozen=True, slots=True)
class AuditSelectionTrace:
    """Complete eligible audit sampling frame for one episode."""

    metadata: EpisodeMetadata
    sampling_frame_id: str
    records: tuple[AuditSelectionRecord, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.metadata, EpisodeMetadata):
            raise StructuralValidationError(
                "metadata must be EpisodeMetadata"
            )
        _nonempty(self.sampling_frame_id, "sampling_frame_id")

        records = tuple(self.records)
        if not records or any(
            not isinstance(record, AuditSelectionRecord)
            for record in records
        ):
            raise StructuralValidationError(
                "records must contain AuditSelectionRecord values"
            )
        if len({record.artifact_id for record in records}) != len(records):
            raise StructuralValidationError(
                "audit selection artifact IDs must be unique"
            )
        object.__setattr__(self, "records", records)


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    dataset_id: str
    role: DatasetRole
    schema_version: str
    graph_id: str
    graph_version: str
    episode_count: int
    independent_group_count: int
    context_observation_mode: ContextObservationMode
    missingness_mechanisms: tuple[MissingnessMechanism, ...]
    contains_hidden_ground_truth: bool
    split_name: str | None = None
    source_dataset_id: str | None = None
    provenance: Mapping[str, Any] = field(default_factory=dict)
    required_artifact_ids: tuple[str, ...] = ("A", "B", "C")
    propensity_required: bool = False
    no_unmeasured_confounding_assumption: bool = False
    missingness_config_ids: tuple[str, ...] = ("none",)
    audit_selection_regime: AuditSelectionRegime | None = None
    audit_selection_unit: AuditSelectionUnit | None = None
    audit_sampling_design: AuditSamplingDesign | None = None
    sampling_frame_id: str | None = None
    selection_rule_id: str | None = None
    selection_rule_version: str | None = None

    def __post_init__(self) -> None:
        for name in ("dataset_id", "schema_version", "graph_id", "graph_version"):
            _nonempty(getattr(self, name), name)
        for name in ("episode_count", "independent_group_count"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise StructuralValidationError(f"{name} must be a non-negative integer")
        _binary(self.contains_hidden_ground_truth, "contains_hidden_ground_truth")
        _binary(self.propensity_required, "propensity_required")
        _binary(
            self.no_unmeasured_confounding_assumption,
            "no_unmeasured_confounding_assumption",
        )
        try:
            object.__setattr__(self, "role", DatasetRole(self.role))
            object.__setattr__(self, "context_observation_mode",
                               ContextObservationMode(self.context_observation_mode))
            object.__setattr__(self, "missingness_mechanisms",
                               tuple(MissingnessMechanism(x) for x in self.missingness_mechanisms))
            if self.audit_selection_regime is not None:
                object.__setattr__(
                    self,
                    "audit_selection_regime",
                    AuditSelectionRegime(self.audit_selection_regime),
                )
            if self.audit_selection_unit is not None:
                object.__setattr__(
                    self,
                    "audit_selection_unit",
                    AuditSelectionUnit(self.audit_selection_unit),
                )
            if self.audit_sampling_design is not None:
                object.__setattr__(
                    self,
                    "audit_sampling_design",
                    AuditSamplingDesign(self.audit_sampling_design),
                )
        except (TypeError, ValueError) as exc:
            raise StructuralValidationError("invalid dataset manifest enum value") from exc
        if not self.missingness_mechanisms:
            raise StructuralValidationError("missingness_mechanisms must not be empty")
        config_ids = tuple(self.missingness_config_ids)
        if not config_ids or any(not isinstance(x, str) or not x.strip() for x in config_ids):
            raise StructuralValidationError("missingness_config_ids must contain non-empty strings")
        if len(set(config_ids)) != len(config_ids):
            raise StructuralValidationError("missingness_config_ids must be unique")
        object.__setattr__(self, "missingness_config_ids", config_ids)
        artifacts = tuple(self.required_artifact_ids)
        if not artifacts or any(not isinstance(x, str) or not x.strip() for x in artifacts):
            raise StructuralValidationError("required_artifact_ids must be non-empty strings")
        if len(set(artifacts)) != len(artifacts):
            raise StructuralValidationError("required_artifact_ids must be unique")
        object.__setattr__(self, "required_artifact_ids", artifacts)
        object.__setattr__(self, "provenance",
                           _freeze_mapping(self.provenance, "provenance"))
        if self.split_name is not None:
            _nonempty(self.split_name, "split_name")
        if self.source_dataset_id is not None:
            _nonempty(self.source_dataset_id, "source_dataset_id")

        selection_fields = (
            self.audit_selection_regime,
            self.audit_selection_unit,
            self.audit_sampling_design,
            self.sampling_frame_id,
            self.selection_rule_id,
            self.selection_rule_version,
        )
        if self.role is DatasetRole.AUDIT_SELECTION:
            if self.source_dataset_id is None:
                raise ProvenanceValidationError(
                    "audit-selection dataset requires source_dataset_id"
                )
            if any(value is None for value in selection_fields):
                raise ProvenanceValidationError(
                    "audit-selection dataset requires regime, unit, sampling design, "
                    "sampling_frame_id, selection_rule_id, and selection_rule_version"
                )
            _nonempty(self.sampling_frame_id, "sampling_frame_id")
            _nonempty(self.selection_rule_id, "selection_rule_id")
            _nonempty(self.selection_rule_version, "selection_rule_version")
            if self.contains_hidden_ground_truth:
                raise ProvenanceValidationError(
                    "audit-selection dataset must not contain hidden ground truth"
                )
        elif any(value is not None for value in selection_fields):
            raise ProvenanceValidationError(
                "audit-selection metadata is only valid for AUDIT_SELECTION datasets"
            )

        if self.role in (DatasetRole.OPERATIONAL, DatasetRole.CALIBRATION) and self.contains_hidden_ground_truth:
            raise ProvenanceValidationError(
                "estimator-facing dataset manifest cannot declare hidden ground truth"
            )
        if self.propensity_required and not self.no_unmeasured_confounding_assumption:
            raise StatisticalValidationError(
                "propensity adjustment requires an explicit no-unmeasured-confounding assumption"
            )


def _validate_action_assignment_provenance(
    artifacts: Sequence[ArtifactObservation],
    policy: RecoveryActionRecord,
) -> None:
    """Keep the policy-level propensity flag consistent with artifact records."""
    for item in artifacts:
        probability = item.action_assignment_probability
        if not item.action_assigned:
            continue
        if policy.assignment_probabilities_recorded and probability is None:
            raise ProvenanceValidationError(
                "policy records action assignment probabilities, but an assigned action "
                "is missing its recorded action assignment probability"
            )
        if not policy.assignment_probabilities_recorded and probability is not None:
            raise ProvenanceValidationError(
                "artifact contains an action assignment probability, but the policy "
                "declares assignment probabilities were not recorded"
            )


def validate_operational_trace(trace: OperationalTrace,
                               manifest: DatasetManifest | None = None) -> None:
    if not isinstance(trace, OperationalTrace):
        raise StructuralValidationError("expected OperationalTrace")
    actual = {item.artifact_id for item in trace.artifacts}
    _validate_action_assignment_provenance(trace.artifacts, trace.action_policy)
    if manifest is not None:
        _require_role(manifest, DatasetRole.OPERATIONAL)
        if actual != set(manifest.required_artifact_ids):
            raise StructuralValidationError("operational trace must contain exactly required artifacts")
        _validate_metadata_manifest(trace.metadata, manifest)
        if trace.context_observation_mode is not manifest.context_observation_mode:
            raise ProvenanceValidationError(
                "trace context observation mode does not match dataset manifest"
            )
        declared_missingness = set(manifest.missingness_mechanisms)
        for item in trace.artifacts:
            if item.missingness_mechanism not in declared_missingness:
                raise ProvenanceValidationError(
                    "artifact missingness mechanism is not declared in dataset manifest"
                )
    for item in trace.artifacts:
        if item.action is RecoveryAction.RECOMPUTE and not item.eligible and item.attempted:
            raise SemanticValidationError("ineligible recomputation cannot be attempted")
        if manifest is not None and manifest.propensity_required and item.eligible:
            if not item.action_assigned:
                raise ProvenanceValidationError(
                    "propensity-required eligible records must have an assigned action"
                )
            if not trace.action_policy.assignment_probabilities_recorded:
                raise ProvenanceValidationError(
                    "propensity-required data must record action assignment probabilities"
                )
            probability = item.action_assignment_probability
            if probability is None:
                raise ProvenanceValidationError(
                    "eligible actions require a recorded action assignment probability"
                )
            if not 0.0 < probability < 1.0:
                raise StatisticalValidationError(
                    "eligible action assignment probabilities must satisfy overlap (0, 1)"
                )


def validate_calibration_trace(trace: CalibrationTrace,
                               manifest: DatasetManifest | None = None) -> None:
    if not isinstance(trace, CalibrationTrace):
        raise StructuralValidationError("expected CalibrationTrace")
    _validate_action_assignment_provenance(trace.artifacts, trace.action_policy)
    if manifest is not None:
        _require_role(manifest, DatasetRole.CALIBRATION)
        if {item.artifact_id for item in trace.artifacts} != set(manifest.required_artifact_ids):
            raise StructuralValidationError("calibration trace must contain exactly required artifacts")
        _validate_metadata_manifest(trace.metadata, manifest)
        if trace.context_observation_mode is not manifest.context_observation_mode:
            raise ProvenanceValidationError(
                "trace context observation mode does not match dataset manifest"
            )
    # A calibration fixture retains the same estimator-visible event contract
    # as an operational episode. Do not collapse these records into marginal
    # counts: shared-context inference needs the joint within-episode pattern.
    if manifest is not None:
        declared_missingness = set(manifest.missingness_mechanisms)
        for item in trace.artifacts:
            if item.missingness_mechanism not in declared_missingness:
                raise ProvenanceValidationError(
                    "artifact missingness mechanism is not declared in dataset manifest"
                )
            if manifest.propensity_required and item.eligible:
                if not item.action_assigned:
                    raise ProvenanceValidationError(
                        "propensity-required eligible records must have an assigned action"
                    )
                if not trace.action_policy.assignment_probabilities_recorded:
                    raise ProvenanceValidationError(
                        "propensity-required data must record action assignment probabilities"
                    )
                probability = item.action_assignment_probability
                if probability is None:
                    raise ProvenanceValidationError(
                        "eligible actions require a recorded action assignment probability"
                    )
                if not 0.0 < probability < 1.0:
                    raise StatisticalValidationError(
                        "eligible action assignment probabilities must satisfy overlap (0, 1)"
                    )


def validate_audit_selection_trace(
    trace: AuditSelectionTrace,
    manifest: DatasetManifest | None = None,
) -> None:
    if not isinstance(trace, AuditSelectionTrace):
        raise StructuralValidationError("expected AuditSelectionTrace")

    if manifest is not None:
        _require_role(manifest, DatasetRole.AUDIT_SELECTION)
        _validate_metadata_manifest(trace.metadata, manifest)

        if trace.sampling_frame_id != manifest.sampling_frame_id:
            raise ProvenanceValidationError(
                "audit selection sampling frame does not match dataset manifest"
            )

        if manifest.audit_selection_regime is AuditSelectionRegime.COVARIATE_DEPENDENT:
            for record in trace.records:
                if not record.selection_covariates:
                    raise ProvenanceValidationError(
                        "covariate-dependent selection requires pre-audit covariates "
                        "for every sampling unit"
                    )
                if (
                    record.covariates_observed_at is None
                    or record.selection_timestamp is None
                    or record.covariate_observation_stage is None
                    or record.covariates_pre_audit is not True
                ):
                    raise ProvenanceValidationError(
                        "covariate-dependent selection requires covariate timestamp, "
                        "observation stage, explicit pre-audit confirmation, and "
                        "selection timestamp"
                    )
                if record.covariates_observed_at >= record.selection_timestamp:
                    raise ProvenanceValidationError(
                        "selection covariates must be observed before audit selection"
                    )


def validate_audit_selection_likelihood_eligibility(
    manifest: DatasetManifest,
) -> None:
    """Gate the initial audit-selection likelihood to supported identifiable designs.

    This is an eligibility check, not a likelihood correction. The initial
    implementation supports independent Bernoulli sampling under uniform-random
    or covariate-dependent selection. Outcome-dependent and dependent sampling
    designs require separate statistical models.
    """
    _require_role(manifest, DatasetRole.AUDIT_SELECTION)
    if manifest.audit_selection_regime is AuditSelectionRegime.OUTCOME_DEPENDENT:
        raise StatisticalValidationError(
            "outcome-dependent audit selection requires an explicit informative-selection "
            "model and is unsupported by the initial likelihood"
        )
    if manifest.audit_sampling_design is not AuditSamplingDesign.INDEPENDENT_BERNOULLI:
        raise StatisticalValidationError(
            "the initial audit-selection likelihood supports independent Bernoulli "
            "sampling only; fixed-size and other dependent designs need separate models"
        )
    if manifest.audit_selection_regime not in (
        AuditSelectionRegime.UNIFORM_RANDOM,
        AuditSelectionRegime.COVARIATE_DEPENDENT,
    ):
        raise StatisticalValidationError(
            "audit-selection regime is unsupported by the initial likelihood"
        )


def validate_integrity_audit(trace: IntegrityAuditTrace,
                             manifest: DatasetManifest | None = None) -> None:
    if not isinstance(trace, IntegrityAuditTrace):
        raise StructuralValidationError("expected IntegrityAuditTrace")
    if manifest is not None:
        _require_role(manifest, DatasetRole.INTEGRITY_AUDIT)
        if {r.artifact_id for r in trace.records} != set(manifest.required_artifact_ids):
            raise StructuralValidationError("audit trace must contain exactly required artifacts")
        _validate_metadata_manifest(trace.metadata, manifest)
    if any(not r.audit_selected for r in trace.records):
        raise ProvenanceValidationError("all integrity audit records must be selected audits")


def validate_dataset_manifest(manifest: DatasetManifest) -> None:
    if not isinstance(manifest, DatasetManifest):
        raise StructuralValidationError("expected DatasetManifest")
    if manifest.episode_count and not manifest.independent_group_count:
        raise StatisticalValidationError("non-empty dataset must declare independent groups")
    if manifest.independent_group_count > manifest.episode_count:
        raise StatisticalValidationError("independent_group_count cannot exceed episode_count")
    if manifest.role in (DatasetRole.OPERATIONAL, DatasetRole.CALIBRATION) and manifest.contains_hidden_ground_truth:
        raise ProvenanceValidationError(
            "estimator-facing data cannot include hidden ground truth"
        )


def validate_dataset(dataset: Sequence[OperationalTrace | CalibrationTrace | IntegrityAuditTrace | AuditSelectionTrace],
                     manifest: DatasetManifest) -> None:
    validate_dataset_manifest(manifest)
    rows = tuple(dataset)
    if len(rows) != manifest.episode_count:
        raise StructuralValidationError("dataset row count does not match manifest episode_count")
    if any(row.metadata.graph_id != manifest.graph_id
           or row.metadata.graph_version != manifest.graph_version for row in rows):
        raise ProvenanceValidationError("dataset graph provenance does not match manifest")
    episode_ids = [row.metadata.episode_id for row in rows]
    if len(set(episode_ids)) != len(episode_ids):
        raise StructuralValidationError("episode IDs must be unique within a dataset")
    group_ids = {row.metadata.group_id for row in rows}
    if len(group_ids) != manifest.independent_group_count:
        raise StatisticalValidationError("group count does not match manifest")
    if manifest.role is DatasetRole.CALIBRATION:
        fixture_ids = [row.calibration_fixture_id
                       for row in rows if isinstance(row, CalibrationTrace)]
        if len(fixture_ids) < 3:
            raise StatisticalValidationError(
                "calibration dataset requires at least three distinct fixtures"
            )
        if len(set(fixture_ids)) != len(fixture_ids):
            raise StructuralValidationError(
                "calibration_fixture_id values must be unique within a calibration dataset"
            )
    expected_type = {
        DatasetRole.OPERATIONAL: OperationalTrace,
        DatasetRole.CALIBRATION: CalibrationTrace,
        DatasetRole.INTEGRITY_AUDIT: IntegrityAuditTrace,
        DatasetRole.AUDIT_SELECTION: AuditSelectionTrace,
    }[manifest.role]
    for row in rows:
        if not isinstance(row, expected_type):
            raise StructuralValidationError("dataset mixes incompatible trace roles")
        if isinstance(row, OperationalTrace):
            validate_operational_trace(row, manifest)
        elif isinstance(row, CalibrationTrace):
            validate_calibration_trace(row, manifest)
        elif isinstance(row, IntegrityAuditTrace):
            validate_integrity_audit(row, manifest)
        else:
            validate_audit_selection_trace(row, manifest)

    if manifest.role is DatasetRole.AUDIT_SELECTION:
        if manifest.audit_selection_regime is AuditSelectionRegime.UNIFORM_RANDOM:
            for row in rows:
                probabilities = {
                    record.inclusion_probability for record in row.records
                }
                if len(probabilities) > 1:
                    raise StatisticalValidationError(
                        "uniform-random audit selection requires equal inclusion "
                        "probabilities within each episode sampling frame"
                    )


def validate_audit_selection_linkage(
    operational_dataset: Sequence[OperationalTrace],
    operational_manifest: DatasetManifest,
    selection_dataset: Sequence[AuditSelectionTrace],
    selection_manifest: DatasetManifest,
    integrity_audit_dataset: Sequence[IntegrityAuditTrace],
    integrity_audit_manifest: DatasetManifest,
) -> None:
    """Validate episode/artifact linkage across operational, selection, and gold-audit data.

    Integrity-audit traces may contain different selected artifact subsets per
    episode. They are therefore validated structurally and against the exact
    selected units, rather than against a fixed manifest-wide artifact set.
    """
    if operational_manifest.role is not DatasetRole.OPERATIONAL:
        raise ProvenanceValidationError("operational manifest must have OPERATIONAL role")
    if selection_manifest.role is not DatasetRole.AUDIT_SELECTION:
        raise ProvenanceValidationError("selection manifest must have AUDIT_SELECTION role")
    if integrity_audit_manifest.role is not DatasetRole.INTEGRITY_AUDIT:
        raise ProvenanceValidationError("integrity manifest must have INTEGRITY_AUDIT role")
    if integrity_audit_manifest.source_dataset_id != operational_manifest.dataset_id:
        raise ProvenanceValidationError(
            "integrity-audit source_dataset_id does not match operational dataset"
        )
    if selection_manifest.audit_selection_unit is not AuditSelectionUnit.EPISODE_ARTIFACT:
        raise ProvenanceValidationError(
            "audit-selection linkage requires EPISODE_ARTIFACT sampling units"
        )
    if selection_manifest.source_dataset_id != operational_manifest.dataset_id:
        raise ProvenanceValidationError(
            "audit-selection source_dataset_id does not match operational dataset"
        )

    validate_dataset(operational_dataset, operational_manifest)
    validate_dataset(selection_dataset, selection_manifest)
    validate_dataset_manifest(integrity_audit_manifest)

    operational_rows = tuple(operational_dataset)
    selection_rows = tuple(selection_dataset)
    audit_rows = tuple(integrity_audit_dataset)

    if len(audit_rows) != integrity_audit_manifest.episode_count:
        raise StructuralValidationError(
            "integrity-audit row count does not match manifest episode_count"
        )
    if any(not isinstance(row, IntegrityAuditTrace) for row in audit_rows):
        raise StructuralValidationError(
            "integrity-audit dataset must contain IntegrityAuditTrace values"
        )
    if any(
        row.metadata.graph_id != integrity_audit_manifest.graph_id
        or row.metadata.graph_version != integrity_audit_manifest.graph_version
        for row in audit_rows
    ):
        raise ProvenanceValidationError(
            "integrity-audit graph provenance does not match manifest"
        )
    audit_episode_ids = [row.metadata.episode_id for row in audit_rows]
    if len(set(audit_episode_ids)) != len(audit_episode_ids):
        raise StructuralValidationError(
            "episode IDs must be unique within integrity-audit dataset"
        )
    if len({row.metadata.group_id for row in audit_rows}) != (
        integrity_audit_manifest.independent_group_count
    ):
        raise StatisticalValidationError(
            "integrity-audit group count does not match manifest"
        )

    operational_by_episode = {row.metadata.episode_id: row for row in operational_rows}
    selection_by_episode = {row.metadata.episode_id: row for row in selection_rows}
    audit_by_episode = {row.metadata.episode_id: row for row in audit_rows}

    if set(selection_by_episode) != set(operational_by_episode):
        raise ProvenanceValidationError(
            "audit-selection episodes must match operational episodes exactly"
        )
    if not set(audit_by_episode).issubset(operational_by_episode):
        raise ProvenanceValidationError(
            "integrity-audit dataset contains an episode absent from operational data"
        )

    def _check_episode_metadata(reference: EpisodeMetadata, candidate: EpisodeMetadata,
                                source: str) -> None:
        fields = (
            "episode_id",
            "group_id",
            "timestamp",
            "graph_id",
            "graph_version",
            "policy_version",
            "missingness_config_id",
        )
        mismatches = [
            name for name in fields
            if getattr(reference, name) != getattr(candidate, name)
        ]
        if mismatches:
            raise ProvenanceValidationError(
                f"{source} metadata mismatch for episode "
                f"{reference.episode_id!r}: {', '.join(mismatches)}"
            )

    for episode_id, operational in operational_by_episode.items():
        selection = selection_by_episode[episode_id]
        _check_episode_metadata(
            operational.metadata, selection.metadata, "audit-selection"
        )

        operational_artifacts = {
            item.artifact_id: item for item in operational.artifacts
        }
        selection_records = {
            item.artifact_id: item for item in selection.records
        }
        if any(item.audit_eligible is None for item in operational.artifacts):
            raise ProvenanceValidationError(
                f"operational episode {episode_id!r} must explicitly declare "
                "audit_eligible for every artifact before audit linkage"
            )

        eligible_ids = {
            artifact_id
            for artifact_id, artifact in operational_artifacts.items()
            if artifact.audit_eligible
        }
        ineligible_selected = {
            artifact_id
            for artifact_id, artifact in operational_artifacts.items()
            if not artifact.audit_eligible and artifact.gold_audit_selected
        }
        if ineligible_selected:
            raise ProvenanceValidationError(
                f"audit-ineligible artifacts cannot be selected in episode "
                f"{episode_id!r}: {sorted(ineligible_selected)}"            )

        if set(selection_records) != eligible_ids:
            raise ProvenanceValidationError(
                f"audit-selection frame for episode {episode_id!r} "
                "must cover exactly the audit-eligible artifact IDs"
            )

        selected_ids = set()
        selected_protocols = set()
        for artifact_id in eligible_ids:
            artifact = operational_artifacts[artifact_id]
            selected = selection_records[artifact_id].audit_selected
            if selected != artifact.gold_audit_selected:
                raise ProvenanceValidationError(
                    f"audit-selection flag disagrees with operational record "
                    f"for episode {episode_id!r}, artifact {artifact_id!r}"
                )
            if selected:
                selected_ids.add(artifact_id)
                selected_protocols.add(artifact.gold_audit_protocol_id)

        audit = audit_by_episode.get(episode_id)
        if not selected_ids:
            if audit is not None:
                raise ProvenanceValidationError(
                    f"episode {episode_id!r} has an integrity-audit trace "
                    "but no selected audit units"
                )
            continue

        if audit is None:
            raise ProvenanceValidationError(
                f"episode {episode_id!r} has selected audit units but no "
                "integrity-audit trace"
            )

        validate_integrity_audit(audit)
        _validate_metadata_manifest(audit.metadata, integrity_audit_manifest)
        _check_episode_metadata(
            operational.metadata, audit.metadata, "integrity-audit"
        )

        audit_records = {record.artifact_id: record for record in audit.records}
        if set(audit_records) != selected_ids:
            raise ProvenanceValidationError(
                f"integrity-audit artifact IDs for episode {episode_id!r} "
                "must match selected audit units exactly"
            )
        if selected_protocols != {audit.audit_protocol_id}:
            raise ProvenanceValidationError(
                f"integrity-audit protocol mismatch for episode {episode_id!r}"
            )

        for artifact_id in selected_ids:
            operational_artifact = operational_artifacts[artifact_id]
            audit_record = audit_records[artifact_id]
            if audit_record.ordinary_label != operational_artifact.initial_verification:
                raise ProvenanceValidationError(
                    f"ordinary audit label mismatch for episode {episode_id!r}, "
                    f"artifact {artifact_id!r}"
                )
            if audit_record.gold_label != operational_artifact.gold_label:
                raise ProvenanceValidationError(
                    f"gold audit label mismatch for episode {episode_id!r}, "
                    f"artifact {artifact_id!r}"
                )


def validate_group_split_isolation(datasets: Mapping[str, Sequence[Any]]) -> None:
    """Ensure an independent group never crosses train/calibration/test splits."""
    if not isinstance(datasets, Mapping):
        raise StructuralValidationError(
            "datasets must be a mapping of split names to rows"
        )

    seen: dict[str, str] = {}
    for split_name, rows in datasets.items():
        _nonempty(split_name, "split name")
        if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)):
            raise StructuralValidationError(
                f"rows for split {split_name!r} must be a sequence"
            )

        for row in rows:
            if not isinstance(
                row,
                (OperationalTrace, CalibrationTrace, IntegrityAuditTrace, AuditSelectionTrace),
            ):
                raise StructuralValidationError(
                    "split rows must be OperationalTrace, CalibrationTrace, "
                    "IntegrityAuditTrace, or AuditSelectionTrace instances"
                )

            group_id = row.metadata.group_id
            previous = seen.get(group_id)
            if previous is not None and previous != split_name:
                raise StatisticalValidationError(
                    f"group {group_id!r} appears in both "
                    f"{previous!r} and {split_name!r}"
                )
            seen[group_id] = split_name


def _require_role(manifest: DatasetManifest, role: DatasetRole) -> None:
    validate_dataset_manifest(manifest)
    if manifest.role is not role:
        raise ProvenanceValidationError(f"expected {role.value} dataset manifest")


def _validate_metadata_manifest(metadata: EpisodeMetadata,
                                manifest: DatasetManifest) -> None:
    if metadata.graph_id != manifest.graph_id or metadata.graph_version != manifest.graph_version:
        raise ProvenanceValidationError("trace graph metadata does not match dataset manifest")
    if metadata.observation_schema_version != manifest.schema_version:
        raise ProvenanceValidationError("trace schema version does not match dataset manifest")
    if metadata.missingness_config_id not in manifest.missingness_config_ids:
        raise ProvenanceValidationError(
            "trace missingness configuration ID is not declared in dataset manifest"
        )