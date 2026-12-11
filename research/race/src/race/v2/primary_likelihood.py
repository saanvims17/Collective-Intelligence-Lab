"""Primary M6.6 likelihood eligibility assessment.

This module intentionally leaves the general trace schema permissive. A trace
may be valid operational evidence while falling outside the conservative
primary conditional-on-actions likelihood.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from race.v2.trace_schema import (
    CalibrationTrace,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    validate_calibration_trace,
    validate_operational_trace,
)


Trace = OperationalTrace | CalibrationTrace


@dataclass(frozen=True, slots=True)
class PrimaryLikelihoodAssessment:
    """Stable, machine-readable reasons why an episode is not primary-fit eligible."""

    eligible: bool
    exclusion_reasons: tuple[str, ...]
    artifact_exclusion_reasons: tuple[tuple[str, str], ...]


def assess_primary_likelihood_eligibility(
    trace: Trace,
    *,
    required_artifact_ids: Sequence[str] = ("A", "B", "C"),
    configured_missingness_mechanisms: Sequence[MissingnessMechanism] = (
        MissingnessMechanism.NONE,
    ),
    gold_audit_selection_supported: bool = False,
) -> PrimaryLikelihoodAssessment:
    """Assess the frozen M6.6 primary likelihood support without coercion.

    The caller must list a missingness mechanism as configured only when its
    likelihood parameters/covariates (or explicit MNAR sensitivity model) are
    available to the fitting procedure. Gold labels are excluded unless the
    caller has independently validated the audit-selection design against the
    dataset protocol. This flag is an eligibility attestation only: it does not
    add a selection-mechanism likelihood factor or correct informative sampling.
    """
    if isinstance(trace, OperationalTrace):
        validate_operational_trace(trace)
    elif isinstance(trace, CalibrationTrace):
        validate_calibration_trace(trace)
    else:
        raise TypeError("trace must be OperationalTrace or CalibrationTrace")

    required = tuple(required_artifact_ids)
    configured = {MissingnessMechanism(value) for value in configured_missingness_mechanisms}
    by_id = {item.artifact_id: item for item in trace.artifacts}
    reasons: list[str] = []
    artifact_reasons: list[tuple[str, str]] = []

    if len(by_id) != len(required) or set(by_id) != set(required):
        reasons.append("REQUIRED_ARTIFACT_SET_MISMATCH")

    for artifact_id in required:
        item = by_id.get(artifact_id)
        if item is None:
            continue

        def exclude(code: str) -> None:
            artifact_reasons.append((artifact_id, code))
            if code not in reasons:
                reasons.append(code)

        if not item.action_assigned or item.action is None:
            exclude("UNASSIGNED_ACTION")

        if item.action is not None and item.action.value == "recompute" and not item.eligibility_evaluated:
            exclude("RECOMPUTE_ELIGIBILITY_NOT_EVALUATED")

        if item.action is not None and item.action.value == "preserve" and item.eligible:
            exclude("PRESERVE_ACTION_MARKED_ELIGIBLE")

        if (
            item.initial_verification is not None
            and item.verification_source is not IntegrityLabelSource.STANDARD_VERIFIER
        ):
            exclude("UNSUPPORTED_INITIAL_VERIFICATION_SOURCE")

        if item.attempted and not item.completed:
            exclude("ATTEMPTED_INCOMPLETE")

        if item.outcome_observed and not item.completed:
            exclude("OBSERVED_OUTCOME_BEFORE_COMPLETION")

        if item.outcome_verified and not item.outcome_observed:
            exclude("VERIFIED_OUTCOME_NOT_OBSERVED")

        if item.attempted and item.completed and not item.outcome_observed:
            mechanism = item.missingness_mechanism
            if mechanism is MissingnessMechanism.UNKNOWN:
                exclude("UNKNOWN_OUTCOME_MISSINGNESS")
            elif mechanism is MissingnessMechanism.MAR:
                exclude("MAR_MISSINGNESS_NOT_SUPPORTED")
            elif mechanism not in configured:
                exclude("MISSINGNESS_MODEL_NOT_CONFIGURED")

        if item.gold_audit_selected and not gold_audit_selection_supported:
            exclude("GOLD_AUDIT_SELECTION_DESIGN_UNSUPPORTED")

    return PrimaryLikelihoodAssessment(
        eligible=not reasons,
        exclusion_reasons=tuple(reasons),
        artifact_exclusion_reasons=tuple(artifact_reasons),
    )
