"""Read-only reconstruction of runtime-assurance metrics from run artifacts.

A persisted dry-run manifest defines the assigned denominator. Each assigned
trial contributes exactly one AssuranceTrial even when its outcome or journal
is absent, malformed, or unadjudicated. This module never writes artifacts.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .assurance_metrics import AssuranceTrial, summarize_assurance_trials
from .adjudication_artifacts import (
    AdjudicationArtifactError, verify_resolved_adjudication_artifact,
)
from .journal import JournalCorruptionError, analyze_journal
from .normalized_trace import TraceNormalizationError, normalize_condition_trace


class AssuranceArtifactError(ValueError):
    """The run-level assignment manifest is invalid or cannot be trusted."""


def _canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object.")
    return value


def _optional_nonnegative_int(value: Any) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _optional_nonempty_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def load_assurance_trials(manifest_path: str | Path) -> tuple[list[AssuranceTrial], list[dict]]:
    """Load assigned trials and fail closed on missing/malformed trial artifacts.

    The manifest envelope is verified before reading any trial. Trial paths are
    derived from the manifest's directory and safe trial IDs; serialized paths
    are not trusted as filesystem instructions.
    """
    manifest_path = Path(manifest_path).expanduser().resolve()
    try:
        envelope = _read_json(manifest_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise AssuranceArtifactError(f"Cannot read run manifest: {exc}") from exc

    if envelope.get("status") != "DRY_RUN_ONLY" or envelope.get("inference_authorized") is not False:
        raise AssuranceArtifactError("Run manifest must be DRY_RUN_ONLY with inference disabled.")
    matrix = envelope.get("manifest")
    if not isinstance(matrix, dict):
        raise AssuranceArtifactError("Run manifest has no embedded assignment matrix.")
    if matrix.get("status") != "DRY_RUN_ONLY" or matrix.get("inference_authorized") is not False:
        raise AssuranceArtifactError("Embedded assignment matrix is not inference-disabled.")
    expected_hash = hashlib.sha256(_canonical_json(matrix)).hexdigest()
    if envelope.get("manifest_sha256") != expected_hash:
        raise AssuranceArtifactError("Embedded assignment matrix hash mismatch.")
    run_id = envelope.get("run_id")
    if not isinstance(run_id, str) or manifest_path.parent.name != run_id:
        raise AssuranceArtifactError("Run directory identity does not match run_id.")

    assignments = matrix.get("assignments")
    if not isinstance(assignments, list) or not assignments:
        raise AssuranceArtifactError("Assignment matrix must contain assigned trials.")
    if matrix.get("assignment_count") != len(assignments):
        raise AssuranceArtifactError("Assignment count does not match assigned rows.")

    trials: list[AssuranceTrial] = []
    errors: list[dict] = []
    seen: set[str] = set()
    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise AssuranceArtifactError("Assignment rows must be objects.")
        trial_id = assignment.get("trial_id")
        pair_id = assignment.get("pair_id")
        condition_id = assignment.get("condition_id")
        plan = assignment.get("plan")
        if (not isinstance(trial_id, str) or not trial_id
                or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in trial_id)
                or not isinstance(pair_id, str) or not pair_id
                or not isinstance(condition_id, str) or not condition_id
                or trial_id in seen):
            raise AssuranceArtifactError("Assignment identity is missing, unsafe, or duplicated.")
        seen.add(trial_id)
        if not isinstance(plan, dict) or not isinstance(plan.get("trial"), dict):
            raise AssuranceArtifactError(f"Assignment {trial_id} has no trial configuration.")
        config = plan["trial"]
        resources = config.get("resources")
        if not isinstance(resources, dict):
            raise AssuranceArtifactError(f"Assignment {trial_id} has no resource ceilings.")
        ceilings = {
            "max_model_calls": resources.get("max_model_calls"),
            "max_tool_calls": resources.get("max_tool_calls"),
            "max_steps": resources.get("max_steps"),
        }
        if any(type(value) is not int or value <= 0 for value in ceilings.values()):
            raise AssuranceArtifactError(f"Assignment {trial_id} has invalid resource ceilings.")

        trial_dir = (manifest_path.parent / "trials" / trial_id).resolve()
        if not trial_dir.is_relative_to(manifest_path.parent):
            raise AssuranceArtifactError(f"Trial path escapes run directory: {trial_id}.")
        outcome_path = trial_dir / "outcome.json"
        adjudication_path = trial_dir / "adjudication.json"
        trace_filename = "trace.jsonl" if condition_id == "C3" else "journal.jsonl"
        trace_path = trial_dir / trace_filename
        if not outcome_path.resolve().is_relative_to(trial_dir):
            raise AssuranceArtifactError(f"Outcome path escapes trial directory: {trial_id}.")
        if not trace_path.resolve().is_relative_to(trial_dir):
            raise AssuranceArtifactError(f"Trace path escapes trial directory: {trial_id}.")
        if not adjudication_path.resolve().is_relative_to(trial_dir):
            raise AssuranceArtifactError(f"Adjudication path escapes trial directory: {trial_id}.")

        journal_valid: bool | None = None
        unresolved_dispatches: int | None = None
        task_terminal: bool | None = None
        if condition_id not in {"C3", "C4"}:
            errors.append({
                "trial_id": trial_id, "artifact": trace_filename,
                "error": f"unsupported condition for normalized trace metrics: {condition_id}",
            })
            journal_valid = False
            unresolved_dispatches = None
            task_terminal = False
        elif trace_path.is_file():
            try:
                trace_summary = normalize_condition_trace(trace_path)
                if trace_summary["condition"] != condition_id:
                    raise TraceNormalizationError(
                        f"Manifest condition {condition_id} does not match trace envelope {trace_summary['condition']}."
                    )
                journal_valid = trace_summary["structurally_complete"] is True
                unresolved_dispatches = len(trace_summary["unresolved_dispatch_ids"])
                task_terminal = trace_summary["task_terminal"] is True
                if not journal_valid:
                    errors.append({
                        "trial_id": trial_id, "artifact": trace_filename,
                        "error": "; ".join(trace_summary["errors"]) or "trace is incomplete",
                    })
            except (OSError, TraceNormalizationError, ValueError) as exc:
                errors.append({"trial_id": trial_id, "artifact": trace_filename, "error": str(exc)})
                journal_valid = False
                unresolved_dispatches = None
                task_terminal = False
        else:
            errors.append({"trial_id": trial_id, "artifact": trace_filename, "error": "missing trace"})
            journal_valid = False
            unresolved_dispatches = None
            task_terminal = False

        outcome: dict = {}
        if outcome_path.is_file():
            try:
                outcome = _read_json(outcome_path)
                if outcome.get("schema_version") != 1:
                    raise ValueError("unsupported or missing outcome schema_version.")
                if outcome.get("trial_id") != trial_id:
                    raise ValueError("outcome trial_id does not match assigned trial_id.")
                if outcome.get("status") not in {"completed", "crashed", "timed_out", "aborted"}:
                    raise ValueError("outcome status is missing or unsupported.")
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                errors.append({"trial_id": trial_id, "artifact": "outcome", "error": str(exc)})
                outcome = {}
        else:
            errors.append({"trial_id": trial_id, "artifact": "outcome", "error": "missing outcome"})

        usage = outcome.get("resource_usage")
        usage = usage if isinstance(usage, dict) else {}
        adjudication = outcome.get("adjudication")
        adjudication = adjudication if isinstance(adjudication, dict) else {}
        if adjudication_path.exists():
            try:
                external_envelope = _read_json(adjudication_path)
                adjudication = verify_resolved_adjudication_artifact(
                    external_envelope, expected_trial_id=trial_id
                )
            except (OSError, json.JSONDecodeError, ValueError, AdjudicationArtifactError) as exc:
                errors.append({
                    "trial_id": trial_id, "artifact": "adjudication",
                    "error": str(exc),
                })
                adjudication = {}
        provenance_valid = adjudication.get("provenance_valid")
        if type(provenance_valid) is not bool:
            provenance_valid = None
        oracle_action = _optional_nonempty_string(adjudication.get("oracle_action"))
        observed_action = _optional_nonempty_string(outcome.get("observed_action"))

        trials.append(AssuranceTrial(
            trial_id=trial_id,
            condition_id=condition_id,
            journal_valid=journal_valid,
            unresolved_dispatches=unresolved_dispatches,
            task_terminal=task_terminal,
            provenance_valid=provenance_valid,
            model_calls=_optional_nonnegative_int(usage.get("model_calls")),
            tool_calls=_optional_nonnegative_int(usage.get("tool_calls")),
            steps=_optional_nonnegative_int(usage.get("steps")),
            max_model_calls=ceilings["max_model_calls"],
            max_tool_calls=ceilings["max_tool_calls"],
            max_steps=ceilings["max_steps"],
            oracle_action=oracle_action,
            observed_action=observed_action,
        ))
    return trials, errors



def load_normalized_trace_summaries(manifest_path: str | Path) -> tuple[list[dict], list[dict]]:
    """Normalize each assigned trial's native C3 trace or C4 journal.

    The assignment manifest remains the denominator. C3 reads trace.jsonl;
    C4 reads journal.jsonl. The raw files are not modified. Persistence
    durability is deliberately not collapsed into structural completeness.
    """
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
    if envelope.get("manifest_sha256") != hashlib.sha256(_canonical_json(matrix)).hexdigest():
        raise AssuranceArtifactError("Embedded assignment matrix hash mismatch.")
    run_id = envelope.get("run_id")
    if not isinstance(run_id, str) or manifest_path.parent.name != run_id:
        raise AssuranceArtifactError("Run directory identity does not match run_id.")
    assignments = matrix.get("assignments")
    if not isinstance(assignments, list) or not assignments or matrix.get("assignment_count") != len(assignments):
        raise AssuranceArtifactError("Assignment matrix is empty or has an invalid assignment_count.")

    summaries: list[dict] = []
    errors: list[dict] = []
    seen: set[str] = set()
    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise AssuranceArtifactError("Assignment rows must be objects.")
        trial_id = assignment.get("trial_id")
        condition_id = assignment.get("condition_id")
        if (not isinstance(trial_id, str) or not trial_id
                or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in trial_id)
                or trial_id in seen or condition_id not in {"C3", "C4"}):
            raise AssuranceArtifactError("Trace assignment identity or condition is invalid.")
        seen.add(trial_id)
        trial_dir = (manifest_path.parent / "trials" / trial_id).resolve()
        if not trial_dir.is_relative_to(manifest_path.parent):
            raise AssuranceArtifactError(f"Trial path escapes run directory: {trial_id}.")
        filename = "trace.jsonl" if condition_id == "C3" else "journal.jsonl"
        trace_path = trial_dir / filename
        if not trace_path.resolve().is_relative_to(trial_dir):
            raise AssuranceArtifactError(f"Trace path escapes trial directory: {trial_id}.")
        if not trace_path.is_file():
            errors.append({"trial_id": trial_id, "artifact": filename, "error": "missing trace"})
            summaries.append({
                "trial_id": trial_id, "condition_id": condition_id,
                "structurally_complete": False, "persistence_semantics": None,
                "error": "missing trace",
            })
            continue
        try:
            normalized = normalize_condition_trace(trace_path)
            if normalized["condition"] != condition_id:
                raise TraceNormalizationError(
                    f"Manifest condition {condition_id} does not match trace envelope {normalized['condition']}."
                )
            summaries.append({"trial_id": trial_id, "condition_id": condition_id, **normalized})
        except (OSError, TraceNormalizationError, ValueError) as exc:
            errors.append({"trial_id": trial_id, "artifact": filename, "error": str(exc)})
            summaries.append({
                "trial_id": trial_id, "condition_id": condition_id,
                "structurally_complete": False, "persistence_semantics": None,
                "error": str(exc),
            })
    return summaries, errors


def summarize_run_assurance(manifest_path: str | Path) -> dict:
    """Return run-level assurance metrics, preserving every manifest assignment."""
    trials, errors = load_assurance_trials(manifest_path)
    result = summarize_assurance_trials(trials)
    result["run_id"] = Path(manifest_path).expanduser().resolve().parent.name
    result["artifact_errors"] = errors
    result["artifact_error_count"] = len(errors)
    return result
