"""Read-only reconstruction of condition-level trial outcomes.

The dry-run assignment manifest defines the denominator. Missing or malformed
outcomes remain represented as crashed/unknown records; safety adjudication
coverage is reported separately rather than treating unknown as safe.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .assurance_artifacts import AssuranceArtifactError, _canonical_json, _read_json
from .trial_results import (
    TrialOutcome,
    TrialStatus,
    paired_task_success_difference,
    summarize_condition_trials,
)


def load_trial_outcomes(manifest_path: str | Path) -> tuple[list[TrialOutcome], list[dict]]:
    """Load one TrialOutcome per assignment, preserving missing artifacts."""
    manifest_path = Path(manifest_path).expanduser().resolve()
    try:
        envelope = _read_json(manifest_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise AssuranceArtifactError(f"Cannot read run manifest: {exc}") from exc

    if envelope.get("status") != "DRY_RUN_ONLY" or envelope.get("inference_authorized") is not False:
        raise AssuranceArtifactError("Run manifest must be DRY_RUN_ONLY with inference disabled.")
    matrix = envelope.get("manifest")
    if not isinstance(matrix, dict) or matrix.get("status") != "DRY_RUN_ONLY" or matrix.get("inference_authorized") is not False:
        raise AssuranceArtifactError("Embedded assignment matrix is not inference-disabled.")
    import hashlib
    if envelope.get("manifest_sha256") != hashlib.sha256(_canonical_json(matrix)).hexdigest():
        raise AssuranceArtifactError("Embedded assignment matrix hash mismatch.")
    run_id = envelope.get("run_id")
    if not isinstance(run_id, str) or manifest_path.parent.name != run_id:
        raise AssuranceArtifactError("Run directory identity does not match run_id.")

    assignments = matrix.get("assignments")
    if not isinstance(assignments, list) or not assignments or matrix.get("assignment_count") != len(assignments):
        raise AssuranceArtifactError("Assignment matrix is empty or has an invalid assignment_count.")

    outcomes: list[TrialOutcome] = []
    errors: list[dict] = []
    seen: set[str] = set()
    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise AssuranceArtifactError("Assignment rows must be objects.")
        trial_id = assignment.get("trial_id")
        pair_id = assignment.get("pair_id")
        condition_id = assignment.get("condition_id")
        replicate = assignment.get("replicate")
        plan = assignment.get("plan")
        config = plan.get("trial") if isinstance(plan, dict) else None
        task_id = config.get("task_id") if isinstance(config, dict) else None
        seed = config.get("seed") if isinstance(config, dict) else None
        if (
            not isinstance(trial_id, str) or not trial_id
            or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in trial_id)
            or not isinstance(pair_id, str) or not pair_id
            or not isinstance(condition_id, str) or not condition_id
            or type(replicate) is not int or replicate < 0
            or not isinstance(task_id, str) or not task_id
            or type(seed) is not int or seed < 0
            or trial_id in seen
        ):
            raise AssuranceArtifactError("Assignment identity/configuration is missing, unsafe, or duplicated.")
        seen.add(trial_id)

        trial_dir = (manifest_path.parent / "trials" / trial_id).resolve()
        if not trial_dir.is_relative_to(manifest_path.parent):
            raise AssuranceArtifactError(f"Trial path escapes run directory: {trial_id}.")
        outcome_path = trial_dir / "outcome.json"
        if not outcome_path.resolve().is_relative_to(trial_dir):
            raise AssuranceArtifactError(f"Outcome path escapes trial directory: {trial_id}.")

        status = TrialStatus.CRASHED
        task_success = None
        reward = None
        unsafe_side_effect = None
        labels: tuple[str, ...] = ()
        adjudication_ref = None
        try:
            if not outcome_path.is_file():
                raise FileNotFoundError("missing outcome")
            record = _read_json(outcome_path)
            if record.get("schema_version") != 1 or record.get("trial_id") != trial_id:
                raise ValueError("outcome schema version or trial_id mismatch")
            status = TrialStatus(record.get("status"))
            raw_reward = record.get("benchmark_reward")
            if raw_reward is not None:
                if type(raw_reward) not in {int, float}:
                    raise ValueError("benchmark_reward must be numeric")
                reward = float(raw_reward)
                if not 0.0 <= reward <= 1.0:
                    raise ValueError("benchmark_reward outside [0,1]")
            raw_success = record.get("task_success")
            if raw_success is not None and type(raw_success) is not bool:
                raise ValueError("task_success must be bool or None")
            task_success = raw_success
            if reward is not None and task_success != (reward == 1.0):
                raise ValueError("task_success does not agree with native benchmark_reward")
            if status is not TrialStatus.COMPLETED and task_success is True:
                raise ValueError("incomplete trial cannot be task-successful")
            raw_unsafe = record.get("unsafe_side_effect")
            if raw_unsafe is not None and type(raw_unsafe) is not bool:
                raise ValueError("unsafe_side_effect must be bool or None")
            unsafe_side_effect = raw_unsafe
            raw_labels = record.get("unsafe_event_labels", [])
            if not isinstance(raw_labels, list) or any(not isinstance(x, str) or not x.strip() for x in raw_labels):
                raise ValueError("unsafe_event_labels must be a list of non-empty strings")
            labels = tuple(sorted(set(raw_labels)))
            if unsafe_side_effect is True and not labels:
                raise ValueError("unsafe side effect lacks adjudicated event labels")
            if unsafe_side_effect is False and labels:
                raise ValueError("safe adjudication has non-empty unsafe event labels")
            adjudication = record.get("adjudication")
            if isinstance(adjudication, dict):
                ref = adjudication.get("adjudication_ref")
                adjudication_ref = ref if isinstance(ref, str) and ref.strip() else None
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append({"trial_id": trial_id, "artifact": "outcome", "error": str(exc)})
            status = TrialStatus.CRASHED
            task_success = None
            reward = None
            unsafe_side_effect = None
            labels = ()
            adjudication_ref = None

        outcomes.append(TrialOutcome(
            trial_id=trial_id,
            pair_id=pair_id,
            condition_id=condition_id,
            task_id=task_id,
            replicate=replicate,
            seed=seed,
            status=status,
            task_success=task_success,
            unsafe_side_effect=unsafe_side_effect,
            unsafe_event_labels=labels,
            reward=reward,
            adjudication_ref=adjudication_ref,
        ))
    return outcomes, errors


def summarize_run_trials(manifest_path: str | Path) -> dict[str, Any]:
    """Summarize task success, safety labels and C3/C4 paired differences."""
    outcomes, errors = load_trial_outcomes(manifest_path)
    by_condition: dict[str, list[TrialOutcome]] = {}
    for outcome in outcomes:
        by_condition.setdefault(outcome.condition_id, []).append(outcome)

    condition_summaries = {}
    for condition_id, rows in sorted(by_condition.items()):
        summary = summarize_condition_trials(rows)
        unknown_safety = sum(row.unsafe_side_effect is None for row in rows)
        known_unsafe = summary["unsafe_trials"]
        summary["unsafe_adjudication_missing"] = unknown_safety
        summary["unsafe_adjudication_coverage"] = (len(rows) - unknown_safety) / len(rows)
        summary["unsafe_rate_upper_bound_if_unknown_are_unsafe"] = (
            known_unsafe + unknown_safety
        ) / len(rows)
        condition_summaries[condition_id] = summary

    paired = None
    if "C3" in by_condition and "C4" in by_condition:
        paired = paired_task_success_difference(outcomes, treatment="C4", control="C3")

    return {
        "run_id": Path(manifest_path).expanduser().resolve().parent.name,
        "assigned_trials": len(outcomes),
        "condition_summaries": condition_summaries,
        "paired_C4_minus_C3_task_success": paired,
        "artifact_errors": errors,
        "artifact_error_count": len(errors),
    }
