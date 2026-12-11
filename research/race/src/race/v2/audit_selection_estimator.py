"""Design-based estimation from episode-artifact gold-audit samples.

The estimator uses recorded inclusion probabilities and selected gold labels.
It never consumes simulator truth. It estimates artifact validity with the
Hájek inverse-probability-weighted ratio estimator and reports group-clustered
uncertainty as a large-sample diagnostic.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from race.v2.trace_schema import (
    AuditSelectionTrace,
    AuditSelectionUnit,
    DatasetManifest,
    DatasetRole,
    IntegrityAuditTrace,
    IntegrityLabelSource,
    StatisticalValidationError,
    validate_audit_selection_likelihood_eligibility,
    validate_dataset,
    validate_integrity_audit,
)


@dataclass(frozen=True, slots=True)
class ArtifactAuditValidityEstimate:
    """Selection diagnostics and IPW validity estimate for one artifact."""

    artifact_id: str
    frame_units: int
    audited_units: int
    observed_selection_rate: float
    mean_recorded_inclusion_probability: float
    selection_rate_residual: float
    unweighted_audit_validity_rate: float
    ipw_hajek_validity_probability: float
    effective_sample_size: float
    contributing_groups: int
    cluster_robust_standard_error: float | None
    approximate_95_percent_interval: tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class AuditValidityEstimationResult:
    """Immutable estimates plus the design/provenance used to produce them."""

    dataset_id: str
    selection_regime: str
    sampling_design: str
    independent_group_count: int
    total_frame_units: int
    audit_protocol_ids: tuple[str, ...]
    estimates: tuple[ArtifactAuditValidityEstimate, ...]


def estimate_audit_validity_probabilities(
    selection_traces: Sequence[AuditSelectionTrace],
    selection_manifest: DatasetManifest,
    integrity_audit_traces: Sequence[IntegrityAuditTrace],
) -> AuditValidityEstimationResult:
    """Estimate artifact validity from selected gold audits under known sampling.

    The sampling frame must be complete and use independent Bernoulli
    selection under a supported uniform-random or covariate-dependent design.
    Every selected episode-artifact unit must have exactly one gold-audit
    label, and no non-selected unit may appear in the gold-audit data.

    For artifact i, the point estimate is the Hájek ratio

        sum_{j: selected} gold_label_j / pi_j
        ---------------------------------------
                 sum_{j: selected} 1 / pi_j

    where pi_j is the recorded, predeclared unit-level inclusion probability.
    The estimator therefore relies on the design probabilities being correct;
    it does not infer or repair an unknown selection mechanism. The reported
    cluster sandwich standard error treats group_id as the independent unit
    and is an asymptotic diagnostic, not a finite-sample coverage guarantee.
    """
    if selection_manifest.role is not DatasetRole.AUDIT_SELECTION:
        raise TypeError("selection_manifest must have AUDIT_SELECTION role")
    if selection_manifest.audit_selection_unit is not AuditSelectionUnit.EPISODE_ARTIFACT:
        raise StatisticalValidationError(
            "validity estimation requires EPISODE_ARTIFACT sampling units"
        )
    selection_rows = tuple(selection_traces)
    audit_rows = tuple(integrity_audit_traces)
    validate_dataset(selection_rows, selection_manifest)
    validate_audit_selection_likelihood_eligibility(selection_manifest)

    selection_by_episode = {
        trace.metadata.episode_id: trace for trace in selection_rows
    }
    expected_selected: dict[tuple[str, str], tuple[str, float, bool]] = {}
    frame_by_artifact: dict[str, list[tuple[str, bool, float]]] = {
        artifact_id: [] for artifact_id in selection_manifest.required_artifact_ids
    }
    groups = {trace.metadata.group_id for trace in selection_rows}

    required_artifacts = set(selection_manifest.required_artifact_ids)
    for trace in selection_rows:
        trace_artifacts = {record.artifact_id for record in trace.records}
        if trace_artifacts != required_artifacts:
            raise StatisticalValidationError(
                f"episode {trace.metadata.episode_id} does not contain the complete "
                "declared episode-artifact sampling frame"
            )
        for record in trace.records:
            if record.artifact_id not in frame_by_artifact:
                raise StatisticalValidationError(
                    f"unexpected artifact in sampling frame: {record.artifact_id}"
                )
            key = (trace.metadata.episode_id, record.artifact_id)
            expected_selected[key] = (
                trace.metadata.group_id,
                record.inclusion_probability,
                record.audit_selected,
            )
            frame_by_artifact[record.artifact_id].append(
                (trace.metadata.group_id, record.audit_selected, record.inclusion_probability)
            )

    observed_labels: dict[tuple[str, str], tuple[str, bool]] = {}
    protocol_ids: set[str] = set()
    for audit in audit_rows:
        validate_integrity_audit(audit)
        episode_id = audit.metadata.episode_id
        selection_trace = selection_by_episode.get(episode_id)
        if selection_trace is None:
            raise StatisticalValidationError(
                f"gold-audit episode {episode_id} is absent from the selection frame"
            )
        if audit.metadata != selection_trace.metadata:
            raise StatisticalValidationError(
                f"episode metadata mismatch for gold-audit episode {episode_id}"
            )
        protocol_ids.add(audit.audit_protocol_id)
        for record in audit.records:
            key = (episode_id, record.artifact_id)
            if key not in expected_selected:
                raise StatisticalValidationError(
                    f"gold audit is outside the declared sampling frame: {key}"
                )
            if not expected_selected[key][2]:
                raise StatisticalValidationError(
                    f"gold audit was recorded for a non-selected unit: {key}"
                )
            if key in observed_labels:
                raise StatisticalValidationError(f"duplicate gold-audit unit: {key}")
            if record.verifier_source is not IntegrityLabelSource.GOLD_STANDARD_AUDIT:
                raise StatisticalValidationError(
                    f"gold label lacks gold-audit provenance: {key}"
                )
            observed_labels[key] = (audit.metadata.group_id, record.gold_label)

    selected_keys = {
        key for key, (_, _, selected) in expected_selected.items() if selected
    }
    missing_selected = selected_keys - set(observed_labels)
    if missing_selected:
        first = sorted(missing_selected)[0]
        raise StatisticalValidationError(
            f"selected sampling unit is missing its gold-audit label: {first}"
        )
    if set(observed_labels) - selected_keys:
        raise StatisticalValidationError("gold-audit labels include non-selected units")


    estimates: list[ArtifactAuditValidityEstimate] = []
    for artifact_id in selection_manifest.required_artifact_ids:
        frame = frame_by_artifact[artifact_id]
        selected_rows = []
        for trace in selection_rows:
            for record in trace.records:
                if record.artifact_id == artifact_id and record.audit_selected:
                    group_id, label = observed_labels[
                        (trace.metadata.episode_id, artifact_id)
                    ]
                    selected_rows.append(
                        (group_id, label, record.inclusion_probability)
                    )

        if not selected_rows:
            raise StatisticalValidationError(
                f"no selected gold audits are available for artifact {artifact_id}"
            )

        weights = [1.0 / probability for _, _, probability in selected_rows]
        labels = [1.0 if label else 0.0 for _, label, _ in selected_rows]
        weight_sum = math.fsum(weights)
        weighted_label_sum = math.fsum(
            weight * label for weight, label in zip(weights, labels)
        )
        estimate = weighted_label_sum / weight_sum
        unweighted = math.fsum(labels) / len(labels)
        effective_n = weight_sum * weight_sum / math.fsum(
            weight * weight for weight in weights
        )

        group_scores = {group_id: 0.0 for group_id in groups}
        contributing_groups: set[str] = set()
        for (group_id, label, _), weight in zip(selected_rows, weights):
            group_scores[group_id] += weight * (float(label) - estimate)
            contributing_groups.add(group_id)

        standard_error = None
        interval = None
        group_count = len(groups)
        if group_count > 1:
            variance = (
                group_count / (group_count - 1)
                * math.fsum(score * score for score in group_scores.values())
                / (weight_sum * weight_sum)
            )
            standard_error = math.sqrt(max(0.0, variance))
            interval = (
                max(0.0, estimate - 1.96 * standard_error),
                min(1.0, estimate + 1.96 * standard_error),
            )

        observed_rate = len(selected_rows) / len(frame)
        mean_probability = math.fsum(row[2] for row in frame) / len(frame)
        estimates.append(
            ArtifactAuditValidityEstimate(
                artifact_id=artifact_id,
                frame_units=len(frame),
                audited_units=len(selected_rows),
                observed_selection_rate=observed_rate,
                mean_recorded_inclusion_probability=mean_probability,
                selection_rate_residual=observed_rate - mean_probability,
                unweighted_audit_validity_rate=unweighted,
                ipw_hajek_validity_probability=estimate,
                effective_sample_size=effective_n,
                contributing_groups=len(contributing_groups),
                cluster_robust_standard_error=standard_error,
                approximate_95_percent_interval=interval,
            )
        )

    return AuditValidityEstimationResult(
        dataset_id=selection_manifest.dataset_id,
        selection_regime=selection_manifest.audit_selection_regime.value,
        sampling_design=selection_manifest.audit_sampling_design.value,
        independent_group_count=selection_manifest.independent_group_count,
        total_frame_units=sum(
            len(rows) for rows in frame_by_artifact.values()
        ),
        audit_protocol_ids=tuple(sorted(protocol_ids)),
        estimates=tuple(estimates),
    )
