"""Finite-frame comparisons for supported audit-validity estimators.

This module implements the unweighted, Horvitz-Thompson, and Hájek methods
predeclared in M6.6-B.2. It reuses B.1's complete-frame and gold-audit
linkage validation; simulator truth is never an estimator input.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from race.v2.audit_selection_estimator import estimate_audit_validity_probabilities
from race.v2.trace_schema import (
    AuditSelectionTrace,
    DatasetManifest,
    IntegrityAuditTrace,
)


@dataclass(frozen=True, slots=True)
class AuditMethodEstimate:
    """Point estimate and design-based uncertainty, when defined."""

    method: str
    point_estimate: float
    standard_error: float | None
    interval_95: tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class ArtifactAuditMethodComparison:
    """Three estimator results and sampling diagnostics for one artifact."""

    artifact_id: str
    frame_units: int
    audited_units: int
    observed_selection_rate: float
    effective_sample_size: float
    unweighted: AuditMethodEstimate
    horvitz_thompson: AuditMethodEstimate
    hajek: AuditMethodEstimate


@dataclass(frozen=True, slots=True)
class AuditValidityMethodComparisonResult:
    """Immutable comparison output for one audit-selection dataset."""

    dataset_id: str
    selection_regime: str
    sampling_design: str
    estimates: tuple[ArtifactAuditMethodComparison, ...]


def _normal_interval(
    estimate: float, variance: float
) -> tuple[float, float]:
    standard_error = math.sqrt(max(0.0, variance))
    return (
        max(0.0, estimate - 1.96 * standard_error),
        min(1.0, estimate + 1.96 * standard_error),
    )


def compare_audit_validity_estimators(
    selection_traces: Sequence[AuditSelectionTrace],
    selection_manifest: DatasetManifest,
    integrity_audit_traces: Sequence[IntegrityAuditTrace],
) -> AuditValidityMethodComparisonResult:
    """Compare unweighted, HT, and Hájek estimates for each artifact.

    The input contract is identical to B.1. The B.1 estimator is called first
    to enforce dataset-role, supported-design, complete-frame, exact-linkage,
    and selected-gold-label validation. The additional estimates then use
    only the validated observed traces and selected gold labels.

    HT and Hájek standard errors use independent-Bernoulli design variance
    estimators for the finite-frame estimand. The unweighted baseline has no
    design-valid interval under unequal inclusion probabilities and therefore
    deliberately reports no standard error or interval.
    """
    traces = tuple(selection_traces)
    audits = tuple(integrity_audit_traces)

    # Reuse the fully validated B.1 boundary rather than weakening its checks.
    estimate_audit_validity_probabilities(
        traces, selection_manifest, audits
    )

    labels: dict[tuple[str, str], bool] = {}
    for audit in audits:
        for record in audit.records:
            labels[(audit.metadata.episode_id, record.artifact_id)] = bool(
                record.gold_label
            )

    estimates: list[ArtifactAuditMethodComparison] = []
    for artifact_id in selection_manifest.required_artifact_ids:
        frame_rows: list[tuple[str, float, bool]] = []
        selected_rows: list[tuple[float, bool]] = []
        for trace in traces:
            for record in trace.records:
                if record.artifact_id != artifact_id:
                    continue
                frame_rows.append(
                    (
                        trace.metadata.episode_id,
                        record.inclusion_probability,
                        record.audit_selected,
                    )
                )
                if record.audit_selected:
                    selected_rows.append(
                        (
                            record.inclusion_probability,
                            labels[(trace.metadata.episode_id, artifact_id)],
                        )
                    )

        frame_count = len(frame_rows)
        selected_count = len(selected_rows)
        if frame_count == 0 or selected_count == 0:
            # B.1 rejects empty frames and artifacts with no selected audits.
            raise ValueError(
                f"validated artifact {artifact_id} unexpectedly has no audit frame"
            )

        inverse_probabilities = [
            1.0 / probability for probability, _ in selected_rows
        ]
        outcomes = [1.0 if label else 0.0 for _, label in selected_rows]
        weight_sum = math.fsum(inverse_probabilities)
        weighted_outcome_sum = math.fsum(
            weight * outcome
            for weight, outcome in zip(inverse_probabilities, outcomes)
        )

        unweighted_value = math.fsum(outcomes) / selected_count
        ht_value = weighted_outcome_sum / frame_count
        ht_variance = math.fsum(
            (1.0 - probability) * outcome * outcome / (probability * probability)
            for (probability, _), outcome in zip(selected_rows, outcomes)
        ) / (frame_count * frame_count)

        hajek_value = weighted_outcome_sum / weight_sum
        hajek_variance = math.fsum(
            (1.0 - probability)
            * (outcome - hajek_value) ** 2
            / (probability * probability)
            for (probability, _), outcome in zip(selected_rows, outcomes)
        ) / (weight_sum * weight_sum)

        effective_sample_size = weight_sum * weight_sum / math.fsum(
            weight * weight for weight in inverse_probabilities
        )
        estimates.append(
            ArtifactAuditMethodComparison(
                artifact_id=artifact_id,
                frame_units=frame_count,
                audited_units=selected_count,
                observed_selection_rate=selected_count / frame_count,
                effective_sample_size=effective_sample_size,
                unweighted=AuditMethodEstimate(
                    method="unweighted",
                    point_estimate=unweighted_value,
                    standard_error=None,
                    interval_95=None,
                ),
                horvitz_thompson=AuditMethodEstimate(
                    method="horvitz_thompson",
                    point_estimate=ht_value,
                    standard_error=math.sqrt(max(0.0, ht_variance)),
                    interval_95=_normal_interval(ht_value, ht_variance),
                ),
                hajek=AuditMethodEstimate(
                    method="hajek",
                    point_estimate=hajek_value,
                    standard_error=math.sqrt(max(0.0, hajek_variance)),
                    interval_95=_normal_interval(hajek_value, hajek_variance),
                ),
            )
        )

    return AuditValidityMethodComparisonResult(
        dataset_id=selection_manifest.dataset_id,
        selection_regime=selection_manifest.audit_selection_regime.value,
        sampling_design=selection_manifest.audit_sampling_design.value,
        estimates=tuple(estimates),
    )
