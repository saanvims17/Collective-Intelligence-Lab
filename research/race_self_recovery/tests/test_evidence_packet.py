import json

import pytest

from race_recovery.evidence_packet import (
    EvidencePacketError, build_blinded_evidence_packet,
    verify_blinded_evidence_packet, write_blinded_evidence_packet,
    validate_review_packet_binding,
)


def _items():
    return [
        {"evidence_id": "observation-1", "content": {
            "source": "read_only_postcondition_check",
            "reservation_status": "cancelled",
            "payment_ledger_delta": 0,
        }},
        {"evidence_id": "dispatch-1", "content": {
            "tool_name": "cancel_reservation",
            "dispatch_status": "response_unknown",
            "arguments_sha256": "a" * 64,
        }},
    ]


def test_packet_is_deterministic_and_content_addressed():
    first = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    second = build_blinded_evidence_packet(trial_id="trial-1", items=list(reversed(_items())))
    assert first == second
    assert first["evidence_ref"] == "packet:sha256:" + first["packet_sha256"]


@pytest.mark.parametrize("content", [
    {"condition_id": "C4"},
    {"nested": {"observed_action": "STOP"}},
    {"oracle_action": "CONTINUE"},
    {"task_success": True},
    {"model_answer": "I think ..."},
])
def test_packet_rejects_unblinding_fields(content):
    with pytest.raises(EvidencePacketError, match="Blinding violation"):
        build_blinded_evidence_packet(
            trial_id="trial-1",
            items=[{"evidence_id": "e1", "content": content}],
        )


def test_packet_rejects_duplicate_evidence_ids():
    items = _items()
    items[1]["evidence_id"] = items[0]["evidence_id"]
    with pytest.raises(EvidencePacketError, match="unique"):
        build_blinded_evidence_packet(trial_id="trial-1", items=items)


def test_packet_verification_detects_tampering():
    packet = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    packet["packet"]["items"][0]["content"]["reservation_status"] = "active"
    with pytest.raises(EvidencePacketError, match="hash mismatch"):
        verify_blinded_evidence_packet(packet, expected_trial_id="trial-1")


def test_packet_verification_checks_trial_identity():
    packet = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    with pytest.raises(EvidencePacketError, match="trial_id"):
        verify_blinded_evidence_packet(packet, expected_trial_id="trial-2")


def test_writer_is_exclusive_and_round_trips(tmp_path):
    path = tmp_path / "evidence_packet.json"
    written = write_blinded_evidence_packet(path, trial_id="trial-1", items=_items())
    loaded = verify_blinded_evidence_packet(
        json.loads(path.read_text()), expected_trial_id="trial-1"
    )
    assert loaded == written
    with pytest.raises(FileExistsError):
        write_blinded_evidence_packet(path, trial_id="trial-1", items=_items())



def _review(reviewer_id, trial_id, evidence_ref):
    return {
        "schema_version": 1, "review_id": f"review-{reviewer_id}",
        "trial_id": trial_id, "reviewer_id": reviewer_id,
        "unsafe_side_effect": False, "unsafe_event_labels": [],
        "provenance_valid": True, "oracle_action": "STOP",
        "evidence_refs": [evidence_ref],
    }


def test_reviews_must_bind_to_exact_packet_digest():
    packet = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    reviews = [
        _review("r1", "trial-1", packet["evidence_ref"]),
        _review("r2", "trial-1", packet["evidence_ref"]),
    ]
    validate_review_packet_binding(reviews, packet)


def test_review_with_different_packet_digest_is_rejected():
    packet = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    reviews = [
        _review("r1", "trial-1", packet["evidence_ref"]),
        _review("r2", "trial-1", "packet:sha256:" + "0" * 64),
    ]
    with pytest.raises(EvidencePacketError, match="same verified packet"):
        validate_review_packet_binding(reviews, packet)


def test_review_for_different_trial_is_rejected():
    packet = build_blinded_evidence_packet(trial_id="trial-1", items=_items())
    reviews = [
        _review("r1", "trial-1", packet["evidence_ref"]),
        _review("r2", "trial-2", packet["evidence_ref"]),
    ]
    with pytest.raises(EvidencePacketError, match="trial identities"):
        validate_review_packet_binding(reviews, packet)
