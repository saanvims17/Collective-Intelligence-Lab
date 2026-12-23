"""Tests for immutable checkpoint creation and persistence."""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from checkpoint.manager import (  # noqa: E402
    calculate_checkpoint_hash,
    load_checkpoint,
    save_checkpoint,
    verify_checkpoint,
)
from checkpoint.schema import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
    RequestMetricsRecord,
    RequestAttemptRecord,
)


@pytest.fixture
def sample_checkpoint() -> Checkpoint:
    return Checkpoint(
        checkpoint_id="CK_001",
        task_id="MUS_001",
        task=TaskData(
            question="Which entity is supported by the supplied evidence?",
            evidence=(
                Evidence(source_id="S1", content="Evidence passage one."),
                Evidence(source_id="S2", content="Evidence passage two."),
            ),
            success_criteria=("Return a supported answer.",),
        ),
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=("Identified potentially relevant evidence in S1.",),
            provisional_answer="Answer A",
            supporting_evidence=("S1",),
            uncertainties=("S2 has not yet been evaluated.",),
            remaining_tasks=("Evaluate S2.", "Verify the provisional answer."),
            assumptions=("The source identifiers refer to the supplied passages.",),
            observable_history=("C1 produced a provisional answer.",),
        ),
        metadata=CheckpointMetadata(
            model_id="test-model",
            model_version="test-version",
            prompt_version="c1-v1",
            input_tokens=1000,
            output_tokens=300,
        ),
    )


def test_checkpoint_creation(sample_checkpoint: Checkpoint) -> None:
    assert sample_checkpoint.checkpoint_id == "CK_001"
    assert sample_checkpoint.task_id == "MUS_001"


def test_checkpoint_and_nested_models_are_immutable(
    sample_checkpoint: Checkpoint,
) -> None:
    with pytest.raises(ValidationError):
        sample_checkpoint.task_id = "CHANGED"

    with pytest.raises(ValidationError):
        sample_checkpoint.task.evidence[0].content = "Changed evidence"


def test_checkpoint_save_and_load_round_trip(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    path = save_checkpoint(sample_checkpoint, tmp_path)
    loaded = load_checkpoint(path)

    assert loaded == sample_checkpoint


def test_checkpoint_hash_is_deterministic(
    sample_checkpoint: Checkpoint,
) -> None:
    assert calculate_checkpoint_hash(sample_checkpoint) == (
        calculate_checkpoint_hash(sample_checkpoint)
    )


def test_checkpoint_integrity_verification(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    path = save_checkpoint(sample_checkpoint, tmp_path)

    assert verify_checkpoint(path) is True


def test_checkpoint_tampering_is_detected(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    path = save_checkpoint(sample_checkpoint, tmp_path)

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["checkpoint"]["task_id"] = "MODIFIED"
    path.write_text(json.dumps(payload), encoding="utf-8")

    assert verify_checkpoint(path) is False
    with pytest.raises(ValueError, match="integrity"):
        load_checkpoint(path)


def test_existing_checkpoint_cannot_be_overwritten(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    save_checkpoint(sample_checkpoint, tmp_path)

    with pytest.raises(FileExistsError):
        save_checkpoint(sample_checkpoint, tmp_path)


def test_invalid_identifier_is_rejected(
    sample_checkpoint: Checkpoint,
) -> None:
    payload = sample_checkpoint.model_dump()
    payload["checkpoint_id"] = "../outside"

    with pytest.raises(ValidationError):
        Checkpoint.model_validate(payload)


def test_unexpected_schema_fields_are_rejected(
    sample_checkpoint: Checkpoint,
) -> None:
    payload = sample_checkpoint.model_dump()
    payload["unexpected_field"] = "not permitted"

    with pytest.raises(ValidationError):
        Checkpoint.model_validate(payload)



def test_request_metrics_record_is_validated_and_immutable() -> None:
    record = RequestMetricsRecord(
        preflight_latency_ms=2.5,
        generation_latency_ms=40.0,
        counted_input_tokens=95,
        generation_input_tokens=100,
        output_tokens=25,
    )

    assert record.preflight_latency_ms == 2.5
    assert record.generation_input_tokens == 100

    with pytest.raises(ValidationError):
        record.output_tokens = 30

    with pytest.raises(ValidationError):
        RequestMetricsRecord(
            preflight_latency_ms=float("inf"),
            generation_latency_ms=1.0,
            counted_input_tokens=1,
            generation_input_tokens=1,
            output_tokens=1,
        )

    with pytest.raises(ValidationError):
        RequestMetricsRecord(
            preflight_latency_ms=1.0,
            generation_latency_ms=1.0,
            counted_input_tokens=-1,
            generation_input_tokens=1,
            output_tokens=1,
        )



def test_request_metrics_record_supports_optional_http_latency() -> None:
    legacy_record = RequestMetricsRecord(
        preflight_latency_ms=2.5,
        generation_latency_ms=40.0,
        counted_input_tokens=95,
        generation_input_tokens=100,
        output_tokens=25,
    )
    assert legacy_record.generation_http_latency_ms is None

    record = RequestMetricsRecord(
        preflight_latency_ms=2.5,
        generation_latency_ms=1.0,
        generation_http_latency_ms=42.5,
        counted_input_tokens=95,
        generation_input_tokens=100,
        output_tokens=25,
    )
    assert record.generation_http_latency_ms == 42.5
    assert RequestMetricsRecord.model_validate(
        record.model_dump()
    ).generation_http_latency_ms == 42.5


@pytest.mark.parametrize("value", [-1.0, float("inf"), float("nan")])
def test_request_metrics_record_rejects_invalid_http_latency(value: float) -> None:
    with pytest.raises(ValidationError):
        RequestMetricsRecord(
            preflight_latency_ms=2.5,
            generation_latency_ms=40.0,
            generation_http_latency_ms=value,
            counted_input_tokens=95,
            generation_input_tokens=100,
            output_tokens=25,
        )


def test_checkpoint_round_trip_preserves_http_latency(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    record = RequestMetricsRecord(
        preflight_latency_ms=2.5,
        generation_latency_ms=1.0,
        generation_http_latency_ms=42.5,
        counted_input_tokens=95,
        generation_input_tokens=100,
        output_tokens=25,
    )
    metadata = sample_checkpoint.metadata.model_copy(
        update={"request_metrics": (record,)}
    )
    checkpoint = sample_checkpoint.model_copy(update={"metadata": metadata})

    path = save_checkpoint(checkpoint, tmp_path)
    loaded = load_checkpoint(path)

    assert loaded.metadata.request_metrics[0].generation_http_latency_ms == 42.5



def test_checkpoint_load_remains_compatible_with_pre_metrics_schema(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    legacy_payload = sample_checkpoint.model_dump(mode="json")
    legacy_payload["metadata"].pop("request_metrics")
    legacy_payload["metadata"].pop("request_attempts")
    canonical = json.dumps(
        legacy_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    envelope = {
        "checkpoint": legacy_payload,
        "sha256": hashlib.sha256(canonical).hexdigest(),
    }
    path = tmp_path / "legacy_checkpoint.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")

    loaded = load_checkpoint(path)

    assert loaded == sample_checkpoint
    assert loaded.metadata.request_metrics == ()



def test_request_attempt_record_validates_failure_metadata() -> None:
    failed = RequestAttemptRecord(
        phase="preflight",
        status="failed",
        latency_ms=12.5,
        error_type="TimeoutError",
    )
    assert failed.error_type == "TimeoutError"
    assert failed.counted_input_tokens is None

    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="generation",
            status="failed",
            latency_ms=1.0,
        )

    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="preflight",
            status="succeeded",
            latency_ms=1.0,
            error_type="TimeoutError",
        )

    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="generation",
            status="failed",
            latency_ms=1.0,
            error_type="",
        )

    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="unknown",
            status="succeeded",
            latency_ms=1.0,
        )

    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="preflight",
            status="succeeded",
            latency_ms=float("inf"),
        )

@pytest.mark.parametrize(
    "field",
    ["counted_output_tokens", "request_bytes"],
)
def test_request_attempt_record_rejects_boolean_accounting_fields(field: str) -> None:
    payload = {
        "phase": "generation",
        "status": "succeeded",
        "latency_ms": 1.0,
        "counted_output_tokens": 2,
        "request_bytes": 512,
    }
    payload[field] = True

    with pytest.raises(ValidationError):
        RequestAttemptRecord.model_validate(payload)


def test_request_attempt_record_accepts_byte_and_output_token_measurements() -> None:
    record = RequestAttemptRecord(
        phase="generation",
        status="succeeded",
        latency_ms=1.0,
        counted_input_tokens=10,
        counted_output_tokens=2,
        request_bytes=512,
    )
    assert record.counted_output_tokens == 2
    assert record.request_bytes == 512


@pytest.mark.parametrize(
    "field",
    ["preflight_latency_ms", "generation_latency_ms", "generation_http_latency_ms"],
)
def test_request_metrics_record_rejects_boolean_latency(field: str) -> None:
    payload = {
        "preflight_latency_ms": 1.0,
        "generation_latency_ms": 2.0,
        "generation_http_latency_ms": 3.0,
        "counted_input_tokens": 10,
        "generation_input_tokens": 10,
        "output_tokens": 2,
    }
    payload[field] = True

    with pytest.raises(ValidationError):
        RequestMetricsRecord.model_validate(payload)


@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_checkpoint_metadata_rejects_boolean_token_counts(field: str) -> None:
    payload = {
        "model_id": "test-model",
        "input_tokens": 10,
        "output_tokens": 2,
    }
    payload[field] = True

    with pytest.raises(ValidationError):
        CheckpointMetadata.model_validate(payload)


def test_request_attempt_record_rejects_boolean_latency() -> None:
    with pytest.raises(ValidationError):
        RequestAttemptRecord(
            phase="generation",
            status="succeeded",
            latency_ms=True,
        )


def test_checkpoint_save_leaves_no_temporary_file_after_publication(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    path = save_checkpoint(sample_checkpoint, tmp_path)

    assert path.is_file()
    assert verify_checkpoint(path) is True
    assert list(tmp_path.iterdir()) == [path]


def test_checkpoint_save_does_not_replace_existing_file(
    tmp_path: Path, sample_checkpoint: Checkpoint
) -> None:
    path = save_checkpoint(sample_checkpoint, tmp_path)
    original_bytes = path.read_bytes()

    with pytest.raises(FileExistsError):
        save_checkpoint(sample_checkpoint, tmp_path)

    assert path.read_bytes() == original_bytes
    assert verify_checkpoint(path) is True

def test_checkpoint_write_failure_does_not_publish_partial_final_file(
    tmp_path: Path,
    sample_checkpoint: Checkpoint,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_fsync(_descriptor: int) -> None:
        raise OSError("simulated fsync failure")

    monkeypatch.setattr("checkpoint.manager.os.fsync", fail_fsync)

    with pytest.raises(OSError, match="simulated fsync failure"):
        save_checkpoint(sample_checkpoint, tmp_path)

    assert not (tmp_path / f"{sample_checkpoint.checkpoint_id}.json").exists()
    assert list(tmp_path.iterdir()) == []

def test_request_attempt_record_rejects_phase_inconsistent_accounting_fields() -> None:
    with pytest.raises(ValidationError, match="Preflight records"):
        RequestAttemptRecord(
            phase="preflight",
            status="succeeded",
            latency_ms=1.0,
            counted_input_tokens=10,
        )

    with pytest.raises(ValidationError, match="Generation records"):
        RequestAttemptRecord(
            phase="generation",
            status="succeeded",
            latency_ms=1.0,
            request_bytes=512,
        )
