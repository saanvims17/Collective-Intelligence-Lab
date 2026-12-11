"""Finite-frame comparisons for supported audit-validity estimators.

This module implements the unweighted, Horvitz-Thompson, Hajek, and
group-fold cross-fitted model-assisted estimators predeclared in M6.6-B.2.
It reuses B.1's complete-frame and gold-audit linkage validation; simulator
truth is never an estimator input.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from race.v2.audit_selection_estimator import estimate_audit_validity_probabilities
from race.v2.trace_schema import (
    AuditSelectionRegime,
    AuditSelectionTrace,
    DatasetManifest,
    IntegrityAuditTrace,
    StatisticalValidationError,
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
    """Estimator results and sampling diagnostics for one artifact."""

    artifact_id: str
    frame_units: int
    audited_units: int
    observed_selection_rate: float
    effective_sample_size: float
    unweighted: AuditMethodEstimate
    horvitz_thompson: AuditMethodEstimate
    hajek: AuditMethodEstimate
    model_assisted: AuditMethodEstimate | None = None
    model_assisted_unavailable_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AuditValidityMethodComparisonResult:
    """Immutable comparison output for one audit-selection dataset."""

    dataset_id: str
    selection_regime: str
    sampling_design: str
    estimates: tuple[ArtifactAuditMethodComparison, ...]


@dataclass(frozen=True, slots=True)
class _FrameUnit:
    episode_id: str
    group_id: str
    inclusion_probability: float
    selected: bool
    covariates: dict[str, object]


@dataclass(frozen=True, slots=True)
class _SelectedUnit:
    group_id: str
    inclusion_probability: float
    outcome: float
    covariates: dict[str, object]


def _normal_interval(estimate: float, variance: float) -> tuple[float, float]:
    standard_error = math.sqrt(max(0.0, variance))
    return (
        max(0.0, estimate - 1.96 * standard_error),
        min(1.0, estimate + 1.96 * standard_error),
    )


def _fit_weighted_least_squares(
    rows: Sequence[_SelectedUnit],
    *,
    use_risk_score: bool,
) -> tuple[float, float]:
    """Fit weighted intercept-only or intercept+risk_score least squares.

    Audit rows receive inverse-inclusion-probability weights. Singular or
    underdetermined fits are reported to the caller; no fallback model is used.
    """
    if not rows:
        raise StatisticalValidationError("training fold has no selected gold audits")
    if not use_risk_score:
        weight_sum = math.fsum(1.0 / row.inclusion_probability for row in rows)
        if weight_sum <= 0.0 or not math.isfinite(weight_sum):
            raise StatisticalValidationError("invalid weighted intercept normal equation")
        intercept = math.fsum(
            (1.0 / row.inclusion_probability) * row.outcome for row in rows
        ) / weight_sum
        return intercept, 0.0

    if len(rows) < 2:
        raise StatisticalValidationError(
            "training fold has fewer than two selected rows for intercept+risk_score"
        )

    weighted_n = weighted_x = weighted_y = 0.0
    weighted_xx = weighted_xy = 0.0
    for row in rows:
        raw_x = row.covariates.get("risk_score")
        if isinstance(raw_x, bool) or not isinstance(raw_x, (int, float)):
            raise StatisticalValidationError(
                "covariate-dependent model requires numeric pre-audit risk_score"
            )
        x = float(raw_x)
        if not math.isfinite(x):
            raise StatisticalValidationError("risk_score must be finite")
        weight = 1.0 / row.inclusion_probability
        weighted_n += weight
        weighted_x += weight * x
        weighted_y += weight * row.outcome
        weighted_xx += weight * x * x
        weighted_xy += weight * x * row.outcome

    determinant = weighted_n * weighted_xx - weighted_x * weighted_x
    scale = max(1.0, abs(weighted_n * weighted_xx), abs(weighted_x * weighted_x))
    if not math.isfinite(determinant) or determinant <= 1e-12 * scale:
        raise StatisticalValidationError(
            "weighted intercept+risk_score normal equations are singular"
        )
    intercept = (weighted_y * weighted_xx - weighted_x * weighted_xy) / determinant
    slope = (weighted_n * weighted_xy - weighted_x * weighted_y) / determinant
    if not math.isfinite(intercept) or not math.isfinite(slope):
        raise StatisticalValidationError("weighted least-squares fit is non-finite")
    return intercept, slope


def _cross_fitted_model_assisted(
    frame: Sequence[_FrameUnit],
    selected: Sequence[_SelectedUnit],
    *,
    regime: AuditSelectionRegime,
) -> tuple[AuditMethodEstimate | None, str | None]:
    """Return group-fold cross-fitted AIPW estimate or explicit fit failure."""
    groups = sorted({unit.group_id for unit in frame})
    if len(groups) < 2:
        return None, "cross-fitting requires at least two independent groups"

    fold_count = min(5, len(groups))
    group_to_fold = {group_id: index % fold_count for index, group_id in enumerate(groups)}
    selected_by_group_fold: dict[int, list[_SelectedUnit]] = {
        fold: [] for fold in range(fold_count)
    }
    for row in selected:
        selected_by_group_fold[group_to_fold[row.group_id]].append(row)

    use_risk_score = regime is AuditSelectionRegime.COVARIATE_DEPENDENT
    predictions: dict[tuple[str, str], float] = {}
    # Fit separately for every held-out fold; no label from a held-out group
    # enters that fold's outcome model.
    for fold in range(fold_count):
        training_rows = [
            row
            for training_fold, rows in selected_by_group_fold.items()
            if training_fold != fold
            for row in rows
        ]
        try:
            intercept, slope = _fit_weighted_least_squares(
                training_rows, use_risk_score=use_risk_score
            )
        except StatisticalValidationError as exc:
            return None, f"fold {fold}: {exc}"

        for unit in frame:
            if group_to_fold[unit.group_id] != fold:
                continue
            if use_risk_score:
                raw_x = unit.covariates.get("risk_score")
                if isinstance(raw_x, bool) or not isinstance(raw_x, (int, float)):
                    return None, "frame unit lacks numeric pre-audit risk_score"
                x = float(raw_x)
                if not math.isfinite(x):
                    return None, "frame unit risk_score is non-finite"
                prediction = intercept + slope * x
            else:
                prediction = intercept
            predictions[(unit.episode_id, unit.group_id)] = min(
                1.0, max(0.0, prediction)
            )

    if len(predictions) != len(frame):
        return None, "cross-fitting did not produce one prediction per frame unit"

    selected_lookup = {row.group_id for row in selected}
    # Preserve a stable mapping from selected outcomes to episode-artifact units
    # by joining on episode_id carried in the frame. A group can contain several
    # episodes, so group_id alone is intentionally not used as the key.
    selected_by_episode: dict[str, _SelectedUnit] = {}
    for unit in frame:
        if unit.selected:
            match = next(
                (
                    row for row in selected
                    if row.group_id == unit.group_id
                    and row.inclusion_probability == unit.inclusion_probability
                    and row.covariates == unit.covariates
                    and row.episode_id == unit.episode_id
                ),
                None,
            )
            if match is not None:
                selected_by_episode[unit.episode_id] = match

    if len(selected_by_episode) != len(selected):
        return None, "selected gold labels could not be aligned to the frame"

    frame_count = len(frame)
    augmentation_terms: list[float] = []
    residual_variance_terms: list[float] = []
    for unit in frame:
        prediction = predictions[(unit.episode_id, unit.group_id)]
        term = prediction
        if unit.selected:
            observed = selected_by_episode[unit.episode_id]
            residual = observed.outcome - prediction
            term += residual / unit.inclusion_probability
            residual_variance_terms.append(
                (1.0 - unit.inclusion_probability)
                * residual * residual
                / (unit.inclusion_probability * unit.inclusion_probability)
            )
        augmentation_terms.append(term)

    estimate = math.fsum(augmentation_terms) / frame_count
    variance = math.fsum(residual_variance_terms) / (frame_count * frame_count)
    if not math.isfinite(estimate) or not math.isfinite(variance):
        return None, "model-assisted estimate or variance is non-finite"
    return (
        AuditMethodEstimate(
            method="cross_fitted_model_assisted",
            point_estimate=estimate,
            standard_error=math.sqrt(max(0.0, variance)),
            interval_95=_normal_interval(estimate, variance),
        ),
        None,
    )


def compare_audit_validity_estimators(
    selection_traces: Sequence[AuditSelectionTrace],
    selection_manifest: DatasetManifest,
    integrity_audit_traces: Sequence[IntegrityAuditTrace],
) -> AuditValidityMethodComparisonResult:
    """Compare unweighted, HT, Hajek, and cross-fitted model-assisted estimates.

    B.1 performs the common role, design, complete-frame, provenance, and
    selected-gold-label validation. The model-assisted method uses group-level
    folds and weighted least squares fitted only on selected gold labels in
    other folds. It is not called doubly robust: the recorded design
    propensities are assumed correct.
    """
    traces = tuple(selection_traces)
    audits = tuple(integrity_audit_traces)
    estimate_audit_validity_probabilities(traces, selection_manifest, audits)

    labels: dict[tuple[str, str], bool] = {}
    for audit in audits:
        for record in audit.records:
            labels[(audit.metadata.episode_id, record.artifact_id)] = bool(record.gold_label)

    regime = selection_manifest.audit_selection_regime
    estimates: list[ArtifactAuditMethodComparison] = []
    for artifact_id in selection_manifest.required_artifact_ids:
        frame: list[_FrameUnit] = []
        selected_rows: list[_SelectedUnit] = []
        for trace in traces:
            for record in trace.records:
                if record.artifact_id != artifact_id:
                    continue
                unit = _FrameUnit(
                    episode_id=trace.metadata.episode_id,
                    group_id=trace.metadata.group_id,
                    inclusion_probability=record.inclusion_probability,
                    selected=record.audit_selected,
                    covariates=dict(record.selection_covariates),
                )
                frame.append(unit)
                if record.audit_selected:
                    selected_rows.append(
                        _SelectedUnit(
                            episode_id=trace.metadata.episode_id,
                            group_id=trace.metadata.group_id,
                            inclusion_probability=record.inclusion_probability,
                            outcome=1.0 if labels[(trace.metadata.episode_id, artifact_id)] else 0.0,
                            covariates=dict(record.selection_covariates),
                        )
                    )

        frame_count = len(frame)
        selected_count = len(selected_rows)
        if frame_count == 0 or selected_count == 0:
            raise StatisticalValidationError(
                f"validated artifact {artifact_id} unexpectedly has no selected audit frame"
            )

        inverse_probabilities = [1.0 / row.inclusion_probability for row in selected_rows]
        outcomes = [row.outcome for row in selected_rows]
        weight_sum = math.fsum(inverse_probabilities)
        weighted_outcome_sum = math.fsum(
            weight * outcome for weight, outcome in zip(inverse_probabilities, outcomes)
        )
        unweighted_value = math.fsum(outcomes) / selected_count
        ht_value = weighted_outcome_sum / frame_count
        ht_variance = math.fsum(
            (1.0 - row.inclusion_probability) * row.outcome * row.outcome
            / (row.inclusion_probability * row.inclusion_probability)
            for row in selected_rows
        ) / (frame_count * frame_count)
        hajek_value = weighted_outcome_sum / weight_sum
        hajek_variance = math.fsum(
            (1.0 - row.inclusion_probability) * (row.outcome - hajek_value) ** 2
            / (row.inclusion_probability * row.inclusion_probability)
            for row in selected_rows
        ) / (weight_sum * weight_sum)
        effective_sample_size = weight_sum * weight_sum / math.fsum(
            weight * weight for weight in inverse_probabilities
        )

        model_assisted, unavailable_reason = _cross_fitted_model_assisted(
            frame, selected_rows, regime=regime
        )
        estimates.append(
            ArtifactAuditMethodComparison(
                artifact_id=artifact_id,
                frame_units=frame_count,
                audited_units=selected_count,
                observed_selection_rate=selected_count / frame_count,
                effective_sample_size=effective_sample_size,
                unweighted=AuditMethodEstimate("unweighted", unweighted_value, None, None),
                horvitz_thompson=AuditMethodEstimate(
                    "horvitz_thompson", ht_value, math.sqrt(max(0.0, ht_variance)),
                    _normal_interval(ht_value, ht_variance),
                ),
                hajek=AuditMethodEstimate(
                    "hajek", hajek_value, math.sqrt(max(0.0, hajek_variance)),
                    _normal_interval(hajek_value, hajek_variance),
                ),
                model_assisted=model_assisted,
                model_assisted_unavailable_reason=unavailable_reason,
            )
        )

    return AuditValidityMethodComparisonResult(
        dataset_id=selection_manifest.dataset_id,
        selection_regime=regime.value,
        sampling_design=selection_manifest.audit_sampling_design.value,
        estimates=tuple(estimates),
    )
