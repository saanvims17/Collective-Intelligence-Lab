"""Contract tests for the M6.6 immutable trace schema."""
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone

import pytest

from race.v2.trace_schema import (
    AuditSamplingDesign,
    AuditSelectionRecord,
    AuditSelectionRegime,
    AuditSelectionTrace,
    AuditSelectionUnit,
    ArtifactObservation,
    AuditArtifactRecord,
    CalibrationTrace,
    ContextObservationMode,
    DatasetManifest,
    DatasetRole,
    EpisodeMetadata,
    IntegrityAuditTrace,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    RecoveryActionRecord,
    ProvenanceValidationError,
    SemanticValidationError,
    StatisticalValidationError,
    StructuralValidationError,
    validate_calibration_trace,
    validate_dataset,
    validate_audit_selection_linkage,
    validate_audit_selection_likelihood_eligibility,
    validate_group_split_isolation,
    validate_integrity_audit,
    validate_operational_trace,
)
from race.v2.transition_engine import RecoveryAction


def _metadata(episode="e1", group="g1"):
    return EpisodeMetadata(
        episode_id=episode,
        group_id=group,
        timestamp=datetime(2026, 12, 10, tzinfo=timezone.utc),
        graph_id="A_to_B_to_C",
        graph_version="1",
        observation_schema_version="1.0",
        policy_version="randomized_v1",
        missingness_config_id="none",
    )


def _policy():
    return RecoveryActionRecord(
        policy_id="randomized_v1",
        assignment_probabilities_recorded=True,
        decision_inputs={"telemetry": "health_signal"},
    )


def _artifact(artifact_id, **changes):
    values = dict(
        artifact_id=artifact_id,
        initial_verification=True,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        action=RecoveryAction.PRESERVE,
        action_assigned=True,
        eligible=False,
        attempted=False,
        completed=False,
        outcome_verified=False,
        recompute_outcome=None,
        outcome_observed=False,
    )
    values.update(changes)
    if "action_assignment_probability" not in changes:
        values["action_assignment_probability"] = (
            0.5 if values["action_assigned"] else None
        )
    return ArtifactObservation(**values)


def _manifest(role=DatasetRole.OPERATIONAL, **changes):
    values = dict(
        dataset_id="ds1",
        role=role,
        schema_version="1.0",
        graph_id="A_to_B_to_C",
        graph_version="1",
        episode_count=1,
        independent_group_count=1,
        context_observation_mode=ContextObservationMode.DIRECT,
        missingness_mechanisms=(MissingnessMechanism.NONE,),
        contains_hidden_ground_truth=False,
    )
    values.update(changes)
    return DatasetManifest(**values)


def test_operational_trace_accepts_observed_schema_and_exact_artifact_set():
    trace = OperationalTrace(
        metadata=_metadata(),
        telemetry={},
        telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )
    validate_operational_trace(trace, _manifest())


def test_records_are_frozen_and_nested_mappings_are_read_only():
    policy = _policy()
    with pytest.raises(FrozenInstanceError):
        policy.policy_id = "changed"
    with pytest.raises(TypeError):
        policy.decision_inputs["new"] = True


def test_nested_metadata_mappings_and_sequences_are_deeply_immutable():
    policy = RecoveryActionRecord(
        policy_id="nested_policy",
        assignment_probabilities_recorded=True,
        decision_inputs={
            "features": {"telemetry": ["healthy", {"score": 0.9}]},
        },
    )
    assert policy.decision_inputs["features"]["telemetry"][0] == "healthy"
    with pytest.raises(TypeError):
        policy.decision_inputs["features"]["new"] = True
    with pytest.raises(TypeError):
        policy.decision_inputs["features"]["telemetry"][1]["score"] = 1.0
    with pytest.raises(AttributeError):
        policy.decision_inputs["features"]["telemetry"].append("changed")


def test_metadata_mapping_rejects_non_string_keys():
    with pytest.raises(StructuralValidationError, match="keys must be strings"):
        RecoveryActionRecord(
            policy_id="invalid_keys",
            assignment_probabilities_recorded=True,
            decision_inputs={1: "not-json-object-key"},
        )


def test_metadata_rejects_non_finite_float_values_recursively():
    for invalid in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(StructuralValidationError, match="NaN or infinite"):
            RecoveryActionRecord(
                policy_id="non_finite_metadata",
                assignment_probabilities_recorded=True,
                decision_inputs={"nested": {"score": invalid}},
            )


def test_metadata_rejects_sets_as_non_json_values():
    with pytest.raises(StructuralValidationError, match="unsupported mutable or non-JSON"):
        RecoveryActionRecord(
            policy_id="set_metadata",
            assignment_probabilities_recorded=True,
            decision_inputs={"labels": {"A", "B"}},
        )


def test_context_observation_modes_enforce_their_information_boundaries():
    with pytest.raises(SemanticValidationError, match="unobserved telemetry"):
        OperationalTrace(
            metadata=_metadata(), telemetry={"signal": 1}, telemetry_observed=False,
            context_observation_mode=ContextObservationMode.DIRECT,
            observed_context_label="H",
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        )
    with pytest.raises(SemanticValidationError, match="cannot expose a direct context label"):
        OperationalTrace(
            metadata=_metadata(), telemetry={"signal": 1}, telemetry_observed=True,
            context_observation_mode=ContextObservationMode.NOISY_TELEMETRY,
            observed_context_label="H",
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        )
    with pytest.raises(SemanticValidationError, match="latent context mode cannot include observed telemetry"):
        OperationalTrace(
            metadata=_metadata(), telemetry={"signal": 1}, telemetry_observed=True,
            context_observation_mode=ContextObservationMode.LATENT,
            observed_context_label=None,
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        )
    with pytest.raises(SemanticValidationError, match="latent context mode cannot include observed telemetry"):
        OperationalTrace(
            metadata=_metadata(), telemetry={}, telemetry_observed=True,
            context_observation_mode=ContextObservationMode.LATENT,
            observed_context_label=None,
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        )
    latent_without_telemetry = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.LATENT,
        observed_context_label=None,
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )
    assert latent_without_telemetry.observed_context_label is None
    partial = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.PARTIAL_LABELS,
        observed_context_label=None,
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )
    assert partial.observed_context_label is None


def test_trace_missingness_config_id_must_be_declared_in_manifest():
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )
    manifest = _manifest(missingness_config_ids=("mcar_v1",))
    with pytest.raises(ProvenanceValidationError, match="missingness configuration ID"):
        validate_operational_trace(trace, manifest)


def test_manifest_accepts_multiple_declared_missingness_config_ids():
    manifest = _manifest(missingness_config_ids=("none", "mcar_v1"))
    assert manifest.missingness_config_ids == ("none", "mcar_v1")


def test_trace_context_mode_must_match_dataset_manifest():
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.PARTIAL_LABELS,
        observed_context_label=None,
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )
    with pytest.raises(ProvenanceValidationError, match="context observation mode"):
        validate_operational_trace(trace, _manifest())


def test_trace_missingness_mechanism_must_be_declared_by_manifest():
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", action=RecoveryAction.RECOMPUTE, eligible=True,
                      attempted=True, completed=True, outcome_observed=False,
                      missingness_mechanism=MissingnessMechanism.MNAR),
            _artifact("B"), _artifact("C"),
        ),
        action_policy=_policy(),
    )
    with pytest.raises(ProvenanceValidationError, match="not declared"):
        validate_operational_trace(trace, _manifest())


def test_attempted_implies_eligible():
    with pytest.raises(SemanticValidationError, match="attempted implies eligible"):
        _artifact("A", action=RecoveryAction.RECOMPUTE, attempted=True)


def test_completed_implies_attempted():
    with pytest.raises(SemanticValidationError, match="completed implies attempted"):
        _artifact("A", action=RecoveryAction.RECOMPUTE, eligible=True, completed=True)


def test_preserve_cannot_be_attempted():
    with pytest.raises(SemanticValidationError, match="PRESERVE"):
        _artifact("A", attempted=True, eligible=True)


def test_attempted_missing_outcome_is_not_encoded_as_failure_or_zero():
    record = _artifact(
        "A",
        action=RecoveryAction.RECOMPUTE,
        eligible=True,
        attempted=True,
        completed=True,
        outcome_observed=False,
        recompute_outcome=None,
        missingness_mechanism=MissingnessMechanism.MNAR,
    )
    assert record.recompute_outcome is None
    assert record.outcome_observed is False


def test_attempted_incomplete_operation_is_not_outcome_missingness():
    record = _artifact(
        "A",
        action=RecoveryAction.RECOMPUTE,
        eligible=True,
        attempted=True,
        completed=False,
        outcome_observed=False,
        recompute_outcome=None,
        missingness_mechanism=MissingnessMechanism.NONE,
    )
    assert record.attempted is True
    assert record.completed is False
    assert record.missingness_mechanism is MissingnessMechanism.NONE


def test_attempted_unobserved_outcome_requires_missingness_declaration():
    with pytest.raises(SemanticValidationError, match="missingness mechanism"):
        _artifact(
            "A", action=RecoveryAction.RECOMPUTE, eligible=True,
            attempted=True, completed=True, outcome_observed=False,
        )


def test_outcome_cannot_be_observed_without_an_attempt():
    with pytest.raises(SemanticValidationError, match="requires an attempted operation"):
        _artifact(
            "A", action=RecoveryAction.RECOMPUTE, eligible=True,
            attempted=False, completed=False, outcome_observed=True,
        )


def test_observed_attempt_requires_explicit_boolean_outcome():
    with pytest.raises(SemanticValidationError, match="must contain recompute_outcome"):
        _artifact(
            "A", action=RecoveryAction.RECOMPUTE, eligible=True,
            attempted=True, completed=True, outcome_observed=True,
        )


def test_gold_label_requires_audit_selection_and_correct_provenance():
    with pytest.raises(SemanticValidationError, match="gold_audit_selected"):
        _artifact("A", gold_label=True)
    with pytest.raises(ProvenanceValidationError, match="GOLD_STANDARD_AUDIT"):
        AuditArtifactRecord(
            artifact_id="A", ordinary_label=True, gold_label=True,
            verifier_source=IntegrityLabelSource.STANDARD_VERIFIER,
            audit_selected=True,
        )


def test_artifact_observation_rejects_gold_audit_as_ordinary_label_source():
    with pytest.raises(ProvenanceValidationError, match="recorded separately in gold_label"):
        _artifact(
            "A",
            verification_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
        )


def test_external_validation_is_a_valid_ordinary_verification_source():
    record = _artifact(
        "A",
        verification_source=IntegrityLabelSource.EXTERNAL_VALIDATION,
    )
    assert record.initial_verification is True
    assert record.verification_source is IntegrityLabelSource.EXTERNAL_VALIDATION
    assert record.gold_label is None


def test_gold_audit_label_remains_separate_from_ordinary_verification_source():
    record = _artifact(
        "A",
        initial_verification=False,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        gold_label=True,
        gold_audit_selected=True,
        gold_audit_protocol_id="double_review_v1",
    )
    assert record.initial_verification is False
    assert record.gold_label is True
    assert record.verification_source is IntegrityLabelSource.STANDARD_VERIFIER


def test_operational_gold_label_requires_audit_protocol_provenance():
    with pytest.raises(StructuralValidationError, match="gold_audit_protocol_id"):
        _artifact("A", gold_label=True, gold_audit_selected=True)

    audited = _artifact(
        "A", gold_label=True, gold_audit_selected=True,
        gold_audit_protocol_id="double_review_v1",
    )
    assert audited.gold_audit_protocol_id == "double_review_v1"


def test_audit_protocol_id_is_rejected_without_gold_audit_selection():
    with pytest.raises(SemanticValidationError, match="requires a selected"):
        _artifact("A", gold_audit_protocol_id="double_review_v1")


def test_operational_manifest_rejects_hidden_ground_truth():
    with pytest.raises(ProvenanceValidationError, match="hidden ground truth"):
        _manifest(contains_hidden_ground_truth=True)


def test_propensity_adjustment_requires_confounding_assumption():
    with pytest.raises(StatisticalValidationError, match="no-unmeasured-confounding"):
        _manifest(propensity_required=True)


@pytest.mark.parametrize(
    "field,value",
    [
        ("propensity_required", "false"),
        ("propensity_required", 1),
        ("propensity_required", None),
        ("no_unmeasured_confounding_assumption", "true"),
        ("no_unmeasured_confounding_assumption", 1),
        ("no_unmeasured_confounding_assumption", None),
    ],
)
def test_manifest_rejects_non_boolean_propensity_flags(field, value):
    with pytest.raises(StructuralValidationError, match=f"{field} must be bool"):
        _manifest(**{field: value})

def test_propensity_required_trace_requires_recorded_assignment_probability():
    manifest = _manifest(
        propensity_required=True,
        no_unmeasured_confounding_assumption=True,
    )
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", eligible=True, action_assignment_probability=None),
            _artifact("B"), _artifact("C"),
        ),
        action_policy=_policy(),
    )
    with pytest.raises(ProvenanceValidationError, match="recorded action assignment probability"):
        validate_operational_trace(trace, manifest)


def test_propensity_required_trace_rejects_zero_or_one_assignment_probability():
    manifest = _manifest(
        propensity_required=True,
        no_unmeasured_confounding_assumption=True,
    )
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", eligible=True, action_assignment_probability=1.0),
            _artifact("B"), _artifact("C"),
        ),
        action_policy=_policy(),
    )
    with pytest.raises(StatisticalValidationError, match="overlap"):
        validate_operational_trace(trace, manifest)


def _calibration_artifacts():
    return (
        _artifact("A"),
        _artifact(
            "B", action=RecoveryAction.RECOMPUTE, eligible=True,
            attempted=True, completed=True, outcome_verified=True,
            recompute_outcome=True, outcome_observed=True,
        ),
        _artifact(
            "C", action=RecoveryAction.RECOMPUTE, eligible=True,
            attempted=True, completed=True, outcome_verified=True,
            outcome_observed=False, recompute_outcome=None,
            missingness_mechanism=MissingnessMechanism.MCAR,
        ),
    )


def _calibration_trace(episode, group, fixture):
    return CalibrationTrace(
        metadata=_metadata(episode, group),
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=_calibration_artifacts(),
        action_policy=_policy(),
        calibration_fixture_id=fixture,
    )


def test_calibration_trace_preserves_joint_episode_level_artifact_events():
    trace = _calibration_trace("e1", "g1", "fixture-1")
    validate_calibration_trace(trace)
    assert tuple(item.artifact_id for item in trace.artifacts) == ("A", "B", "C")
    assert trace.artifacts[1].attempted is True
    assert trace.artifacts[1].recompute_outcome is True
    assert trace.artifacts[2].attempted is True
    assert trace.artifacts[2].outcome_observed is False
    assert trace.artifacts[2].recompute_outcome is None


def test_calibration_dataset_requires_three_distinct_valid_fixtures():
    rows = [
        _calibration_trace(f"e{i}", f"g{i}", f"fixture-{i}")
        for i in range(1, 4)
    ]
    manifest = _manifest(
        role=DatasetRole.CALIBRATION,
        episode_count=3,
        independent_group_count=3,
        missingness_mechanisms=(
            MissingnessMechanism.NONE,
            MissingnessMechanism.MCAR,
        ),
    )
    validate_dataset(rows, manifest)

    with pytest.raises(StatisticalValidationError, match="three distinct fixtures"):
        validate_dataset(rows[:2], _manifest(
            role=DatasetRole.CALIBRATION,
            episode_count=2,
            independent_group_count=2,
            missingness_mechanisms=(
                MissingnessMechanism.NONE,
                MissingnessMechanism.MCAR,
            ),
        ))


def test_calibration_trace_rejects_conflicting_artifact_set():
    trace = CalibrationTrace(
        metadata=_metadata(),
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B")),
        action_policy=_policy(),
        calibration_fixture_id="fixture-incomplete",
    )
    with pytest.raises(StructuralValidationError, match="exactly required artifacts"):
        validate_calibration_trace(trace, _manifest(
            role=DatasetRole.CALIBRATION,
            context_observation_mode=ContextObservationMode.DIRECT,
        ))


def test_latent_calibration_episode_cannot_expose_direct_context_label():
    with pytest.raises(SemanticValidationError, match="cannot expose a context label"):
        CalibrationTrace(
            metadata=_metadata(),
            context_observation_mode=ContextObservationMode.LATENT,
            observed_context_label="H",
            artifacts=_calibration_artifacts(),
            action_policy=_policy(),
            calibration_fixture_id="fixture-latent-label-leak",
        )


def test_calibration_manifest_rejects_hidden_ground_truth():
    with pytest.raises(ProvenanceValidationError, match="hidden ground truth"):
        _manifest(
            role=DatasetRole.CALIBRATION,
            contains_hidden_ground_truth=True,
        )


def test_calibration_trace_enforces_declared_missingness_mechanism():
    trace = CalibrationTrace(
        metadata=_metadata(),
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A"),
            _artifact(
                "B", action=RecoveryAction.RECOMPUTE, eligible=True,
                attempted=True, completed=True, outcome_verified=True,
                outcome_observed=False,
                missingness_mechanism=MissingnessMechanism.MNAR,
            ),
            _artifact("C"),
        ),
        action_policy=_policy(),
        calibration_fixture_id="fixture-mnar",
    )
    with pytest.raises(ProvenanceValidationError, match="not declared"):
        validate_calibration_trace(trace, _manifest(
            role=DatasetRole.CALIBRATION,
            context_observation_mode=ContextObservationMode.DIRECT,
        ))


def test_propensity_required_calibration_trace_requires_overlap_probability():
    trace = CalibrationTrace(
        metadata=_metadata(),
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A"),
            _artifact(
                "B", action=RecoveryAction.RECOMPUTE, eligible=True,
                action_assignment_probability=1.0,
            ),
            _artifact("C"),
        ),
        action_policy=_policy(),
        calibration_fixture_id="fixture-propensity",
    )
    manifest = _manifest(
        role=DatasetRole.CALIBRATION,
        context_observation_mode=ContextObservationMode.DIRECT,
        propensity_required=True,
        no_unmeasured_confounding_assumption=True,
    )
    with pytest.raises(StatisticalValidationError, match="overlap"):
        validate_calibration_trace(trace, manifest)


def test_audit_selection_trace_accepts_complete_sampling_frame():
    trace = AuditSelectionTrace(
        metadata=_metadata(),
        sampling_frame_id="frame-001",
        records=(
            AuditSelectionRecord(
                artifact_id="A",
                audit_selected=True,
                inclusion_probability=0.2,
                selection_covariates={"risk_score": 0.7},
            ),
            AuditSelectionRecord(
                artifact_id="B",
                audit_selected=False,
                inclusion_probability=0.2,
                selection_covariates={"risk_score": 0.3},
            ),
        ),
    )

    assert trace.sampling_frame_id == "frame-001"
    assert len(trace.records) == 2
    assert trace.records[0].audit_selected is True
    assert trace.records[1].audit_selected is False
    assert trace.records[0].inclusion_probability == 0.2


def test_audit_selection_record_rejects_zero_inclusion_probability():
    with pytest.raises(StatisticalValidationError, match="greater than zero"):
        AuditSelectionRecord(
            artifact_id="A",
            audit_selected=True,
            inclusion_probability=0.0,
        )


def test_audit_selection_record_rejects_negative_probability():
    with pytest.raises(StructuralValidationError, match="between 0 and 1"):
        AuditSelectionRecord(
            artifact_id="A",
            audit_selected=True,
            inclusion_probability=-0.1,
        )


def test_audit_selection_record_rejects_non_finite_probability():
    for invalid in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(StructuralValidationError, match="finite"):
            AuditSelectionRecord(
                artifact_id="A",
                audit_selected=True,
                inclusion_probability=invalid,
            )


def test_audit_selection_record_accepts_probability_one():
    record = AuditSelectionRecord(
        artifact_id="A",
        audit_selected=True,
        inclusion_probability=1.0,
    )
    assert record.inclusion_probability == 1.0


def test_audit_selection_record_requires_boolean_selection_flag():
    with pytest.raises(StructuralValidationError, match="audit_selected must be bool"):
        AuditSelectionRecord(
            artifact_id="A",
            audit_selected=1,
            inclusion_probability=0.5,
        )


def test_audit_selection_trace_rejects_duplicate_artifact_ids():
    record = AuditSelectionRecord(
        artifact_id="A",
        audit_selected=True,
        inclusion_probability=0.5,
    )
    with pytest.raises(StructuralValidationError, match="must be unique"):
        AuditSelectionTrace(
            metadata=_metadata(),
            sampling_frame_id="frame-duplicate",
            records=(record, record),
        )


def test_audit_selection_trace_requires_selection_records():
    with pytest.raises(StructuralValidationError, match="AuditSelectionRecord"):
        AuditSelectionTrace(
            metadata=_metadata(),
            sampling_frame_id="frame-empty",
            records=(),
        )


def test_audit_selection_covariates_are_deeply_immutable():
    record = AuditSelectionRecord(
        artifact_id="A",
        audit_selected=True,
        inclusion_probability=0.5,
        selection_covariates={
            "risk": {"score": 0.8},
            "signals": ["warning", "timeout"],
        },
    )

    with pytest.raises(TypeError):
        record.selection_covariates["new"] = True

    with pytest.raises(TypeError):
        record.selection_covariates["risk"]["score"] = 0.1

    with pytest.raises(AttributeError):
        record.selection_covariates["signals"].append("changed")


def test_audit_selection_regime_and_unit_enums_are_stable():
    assert AuditSelectionRegime.UNIFORM_RANDOM.value == "uniform_random"
    assert AuditSelectionRegime.COVARIATE_DEPENDENT.value == "covariate_dependent"
    assert AuditSelectionRegime.OUTCOME_DEPENDENT.value == "outcome_dependent"
    assert AuditSelectionUnit.EPISODE_ARTIFACT.value == "episode_artifact"


def test_integrity_audit_is_distinct_and_requires_selected_gold_records():
    trace = IntegrityAuditTrace(
        metadata=_metadata(),
        records=tuple(
            AuditArtifactRecord(
                artifact_id=a, ordinary_label=True, gold_label=True,
                verifier_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
                audit_selected=True,
            )
            for a in ("A", "B", "C")
        ),
        audit_protocol_id="double_review_v1",
        audit_selection_probability=0.2,
    )
    validate_integrity_audit(trace, _manifest(
        role=DatasetRole.INTEGRITY_AUDIT,
        context_observation_mode=ContextObservationMode.DIRECT,
    ))


def test_dataset_enforces_manifest_episode_and_group_counts():
    rows = [
        OperationalTrace(
            metadata=_metadata("e1", "g1"), telemetry={}, telemetry_observed=False,
            context_observation_mode=ContextObservationMode.DIRECT,
            observed_context_label="H",
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        )
    ]
    validate_dataset(rows, _manifest())
    # Two episodes are valid, but they belong to only one independent group.
    rows.append(OperationalTrace(
        metadata=_metadata("e2", "g1"), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    ))
    wrong = _manifest(episode_count=2, independent_group_count=2)
    with pytest.raises(StatisticalValidationError, match="group count"):
        validate_dataset(rows, wrong)


def test_group_cannot_cross_train_calibration_and_test_splits():
    rows_a = [OperationalTrace(
        metadata=_metadata("e1", "same-group"), telemetry={},
        telemetry_observed=False, context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )]
    rows_b = [OperationalTrace(
        metadata=_metadata("e2", "same-group"), telemetry={},
        telemetry_observed=False, context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
        action_policy=_policy(),
    )]
    with pytest.raises(StatisticalValidationError, match="appears in both"):
        validate_group_split_isolation({"train": rows_a, "test": rows_b})


def test_group_split_isolation_allows_repeated_group_within_same_split():
    rows = [
        OperationalTrace(
            metadata=_metadata("e1", "group-1"), telemetry={},
            telemetry_observed=False,
            context_observation_mode=ContextObservationMode.DIRECT,
            observed_context_label="H",
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        ),
        OperationalTrace(
            metadata=_metadata("e2", "group-1"), telemetry={},
            telemetry_observed=False,
            context_observation_mode=ContextObservationMode.DIRECT,
            observed_context_label="H",
            artifacts=(_artifact("A"), _artifact("B"), _artifact("C")),
            action_policy=_policy(),
        ),
    ]

    validate_group_split_isolation({"train": rows})


def test_group_split_isolation_allows_empty_splits():
    validate_group_split_isolation({
        "train": [],
        "calibration": [],
        "test": [],
    })


def test_group_split_isolation_rejects_empty_split_name():
    with pytest.raises(StructuralValidationError, match="split name"):
        validate_group_split_isolation({"": []})


def test_group_split_isolation_rejects_malformed_row():
    with pytest.raises(
        StructuralValidationError,
        match="split rows must be",
    ):
        validate_group_split_isolation({"train": [object()]})



def test_eligibility_evaluation_is_distinct_from_ineligible_result():
    not_evaluated = _artifact("A", eligibility_evaluated=False)
    evaluated_ineligible = _artifact(
        "A", eligibility_evaluated=True, eligible=False
    )
    assert not_evaluated.eligibility_evaluated is False
    assert evaluated_ineligible.eligibility_evaluated is True
    with pytest.raises(SemanticValidationError, match="eligibility to have been evaluated"):
        _artifact("A", eligibility_evaluated=False, eligible=True)


def test_execution_cannot_be_recorded_before_eligibility_evaluation():
    with pytest.raises(SemanticValidationError, match="eligible requires prerequisite eligibility"):
        _artifact(
            "A", eligibility_evaluated=False, action=RecoveryAction.RECOMPUTE,
            attempted=True, eligible=True,
        )


def test_unassigned_action_is_distinct_from_assigned_preserve():
    unassigned = _artifact("A", action=None, action_assigned=False)
    assigned_preserve = _artifact("A", action=RecoveryAction.PRESERVE)
    assert unassigned.action is None
    assert unassigned.action_assigned is False
    assert assigned_preserve.action is RecoveryAction.PRESERVE
    assert assigned_preserve.action_assigned is True


def test_unassigned_action_rejects_action_value_or_propensity():
    with pytest.raises(SemanticValidationError, match="unassigned action must have action=None"):
        _artifact("A", action_assigned=False)
    with pytest.raises(SemanticValidationError, match="cannot have an action assignment probability"):
        _artifact(
            "A", action=None, action_assigned=False,
            action_assignment_probability=0.5,
        )


def test_propensity_required_data_rejects_eligible_record_without_action_assignment():
    manifest = _manifest(
        propensity_required=True,
        no_unmeasured_confounding_assumption=True,
    )
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", eligible=True, action=None, action_assigned=False),
            _artifact("B"), _artifact("C"),
        ),
        action_policy=_policy(),
    )
    with pytest.raises(ProvenanceValidationError, match="must have an assigned action"):
        validate_operational_trace(trace, manifest)




def test_policy_probability_flag_requires_probabilities_for_assigned_actions():
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", action_assignment_probability=None),
            _artifact("B"), _artifact("C"),
        ),
        action_policy=_policy(),
    )
    with pytest.raises(ProvenanceValidationError, match="missing its recorded action assignment probability"):
        validate_operational_trace(trace)


def test_policy_without_probability_logging_rejects_artifact_propensity():
    policy = RecoveryActionRecord(
        policy_id="legacy_policy_v3",
        assignment_probabilities_recorded=False,
        assignment_regime="historical_policy",
    )
    trace = OperationalTrace(
        metadata=_metadata(), telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(
            _artifact("A", action_assignment_probability=None),
            _artifact("B", action_assignment_probability=None),
            _artifact("C", action_assignment_probability=0.5),
        ),
        action_policy=policy,
    )
    with pytest.raises(ProvenanceValidationError, match="declares assignment probabilities were not recorded"):
        validate_operational_trace(trace)


def test_randomized_assignment_requires_recorded_known_probabilities():
    from race.v2.trace_schema import ProvenanceValidationError

    with pytest.raises(ProvenanceValidationError, match="randomized assignment"):
        RecoveryActionRecord(
            policy_id="randomized_without_probabilities",
            assignment_probabilities_recorded=False,
        )


def test_historical_policy_may_have_unavailable_assignment_probabilities():
    from race.v2.trace_schema import ActionAssignmentRegime

    policy = RecoveryActionRecord(
        policy_id="legacy_policy_v3",
        assignment_probabilities_recorded=False,
        assignment_regime="historical_policy",
        decision_inputs={"risk_score": 0.7},
    )

    assert policy.assignment_regime is ActionAssignmentRegime.HISTORICAL_POLICY
    assert policy.assignment_probabilities_recorded is False


def test_unknown_action_assignment_regime_is_rejected():
    with pytest.raises(StructuralValidationError, match="invalid assignment_regime"):
        RecoveryActionRecord(
            policy_id="unknown_policy",
            assignment_probabilities_recorded=True,
            assignment_regime="adaptive_magic",
        )

def _audit_selection_manifest(**changes):
    values = dict(
        role=DatasetRole.AUDIT_SELECTION,
        source_dataset_id="ds1",
        audit_selection_regime=AuditSelectionRegime.UNIFORM_RANDOM,
        audit_selection_unit=AuditSelectionUnit.EPISODE_ARTIFACT,
        sampling_frame_id="frame_v1",
        selection_rule_id="uniform_random_v1",
        selection_rule_version="1.0",
        audit_sampling_design=AuditSamplingDesign.INDEPENDENT_BERNOULLI,
    )
    values.update(changes)
    return _manifest(**values)


def test_audit_selection_manifest_accepts_complete_design_contract():
    manifest = _audit_selection_manifest()
    assert manifest.role is DatasetRole.AUDIT_SELECTION
    assert manifest.source_dataset_id == "ds1"
    assert manifest.audit_selection_regime is AuditSelectionRegime.UNIFORM_RANDOM
    assert manifest.audit_selection_unit is AuditSelectionUnit.EPISODE_ARTIFACT


def test_audit_selection_manifest_requires_source_dataset_id():
    with pytest.raises(ProvenanceValidationError):
        _audit_selection_manifest(source_dataset_id=None)


@pytest.mark.parametrize(
    "field",
    ["audit_selection_regime", "audit_selection_unit", "audit_sampling_design",
     "sampling_frame_id", "selection_rule_id", "selection_rule_version"],
)
def test_audit_selection_manifest_requires_every_design_field(field):
    with pytest.raises(ProvenanceValidationError):
        _audit_selection_manifest(**{field: None})

@pytest.mark.parametrize(
    "field,value",
    [("sampling_frame_id", ""), ("selection_rule_id", " ")],
)
def test_audit_selection_manifest_rejects_empty_design_identifiers(field, value):
    with pytest.raises(StructuralValidationError):
        _audit_selection_manifest(**{field: value})


def test_audit_selection_manifest_rejects_hidden_ground_truth():
    with pytest.raises(ProvenanceValidationError):
        _audit_selection_manifest(contains_hidden_ground_truth=True)


@pytest.mark.parametrize(
    "role",
    [DatasetRole.OPERATIONAL, DatasetRole.CALIBRATION,
     DatasetRole.INTEGRITY_AUDIT],
)
def test_non_selection_manifest_rejects_audit_selection_metadata(role):
    with pytest.raises(ProvenanceValidationError):
        _manifest(
            role=role,
            audit_selection_regime=AuditSelectionRegime.UNIFORM_RANDOM,
        )


def test_existing_integrity_audit_manifest_remains_backward_compatible():
    manifest = _manifest(role=DatasetRole.INTEGRITY_AUDIT)
    assert manifest.audit_selection_regime is None
    assert manifest.audit_selection_unit is None
    assert manifest.sampling_frame_id is None
    assert manifest.selection_rule_id is None



def _audit_selection_trace(
    *,
    episode="e1",
    group="g1",
    frame="frame_v1",
    probabilities=(0.5, 0.5),
    covariates=None,
):
    covariates = covariates or ({}, {})
    return AuditSelectionTrace(
        metadata=_metadata(episode=episode, group=group),
        sampling_frame_id=frame,
        records=tuple(
            AuditSelectionRecord(
                artifact_id=artifact_id,
                audit_selected=(index == 0),
                inclusion_probability=probability,
                selection_covariates=covariates[index],
                covariates_observed_at=(
                    datetime(2026, 12, 9, tzinfo=timezone.utc)
                    if covariates[index] else None
                ),
                covariate_observation_stage=("pre_audit" if covariates[index] else None),
                covariates_pre_audit=(True if covariates[index] else None),
                selection_timestamp=(
                    datetime(2026, 12, 10, tzinfo=timezone.utc)
                    if covariates[index] else None
                ),
            )
            for index, (artifact_id, probability) in enumerate(
                zip(("A", "B"), probabilities)
            )
        ),
    )


def _audit_selection_dataset_manifest(**changes):
    values = dict(
        role=DatasetRole.AUDIT_SELECTION,
        source_dataset_id="ds1",
        audit_selection_regime=AuditSelectionRegime.UNIFORM_RANDOM,
        audit_selection_unit=AuditSelectionUnit.EPISODE_ARTIFACT,
        sampling_frame_id="frame_v1",
        selection_rule_id="uniform_random_v1",
        selection_rule_version="1.0",
        audit_sampling_design=AuditSamplingDesign.INDEPENDENT_BERNOULLI,
    )
    values.update(changes)
    return _manifest(**values)



def _linked_audit_fixture(
    *,
    selected=True,
    selection_source="ops_ds",
    audit_source="ops_ds",
    selection_artifacts=("A", "B", "C"),
    audit_artifacts=("A",),
    ordinary_label=True,
    gold_label=True,
    audit_protocol="double_review_v1",
    audit_eligible_artifacts=("A", "B", "C"),
    declare_audit_eligibility=True,
):
    operational_artifacts = []
    for artifact_id in ("A", "B", "C"):
        changes = {
            "audit_eligible": (
                artifact_id in audit_eligible_artifacts
                if declare_audit_eligibility
                else None
            )
        }
        if artifact_id == "A":
            changes.update(
                gold_audit_selected=selected,
                gold_label=True if selected else None,
                gold_audit_protocol_id=(
                    "double_review_v1" if selected else None
                ),
            )
        operational_artifacts.append(_artifact(artifact_id, **changes))

    operational = OperationalTrace(
        metadata=_metadata(),
        telemetry={},
        telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=tuple(operational_artifacts),
        action_policy=_policy(),
    )

    selection = AuditSelectionTrace(
        metadata=_metadata(),
        sampling_frame_id="frame_v1",
        records=tuple(
            AuditSelectionRecord(
                artifact_id=artifact_id,
                audit_selected=(selected and artifact_id == "A"),
                inclusion_probability=0.5,
            )
            for artifact_id in selection_artifacts
        ),
    )

    audit = (
        IntegrityAuditTrace(
            metadata=_metadata(),
            records=tuple(
                AuditArtifactRecord(
                    artifact_id=artifact_id,
                    ordinary_label=ordinary_label,
                    gold_label=gold_label,
                    verifier_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
                    audit_selected=True,
                )
                for artifact_id in audit_artifacts
            ),
            audit_protocol_id=audit_protocol,
        )
        if audit_artifacts
        else None
    )

    operational_manifest = _manifest(dataset_id="ops_ds")
    selection_manifest = _audit_selection_dataset_manifest(
        source_dataset_id=selection_source,
    )
    audit_manifest = _manifest(
        role=DatasetRole.INTEGRITY_AUDIT,
        dataset_id="audit_ds",
        source_dataset_id=audit_source,
    )

    return (
        [operational],
        operational_manifest,
        [selection],
        selection_manifest,
        [audit] if selected and audit is not None else [],
        audit_manifest if selected and audit is not None else _manifest(
            role=DatasetRole.INTEGRITY_AUDIT,
            dataset_id="audit_ds",
            source_dataset_id=audit_source,
            episode_count=0,
            independent_group_count=0,
        ),
    )


def _validate_linked_fixture(fixture):
    validate_audit_selection_linkage(*fixture)


def test_audit_selection_linkage_accepts_consistent_selected_subset():
    _validate_linked_fixture(_linked_audit_fixture())


def test_audit_selection_linkage_rejects_wrong_integrity_audit_source():
    fixture = _linked_audit_fixture(audit_source="different_ops_ds")
    with pytest.raises(ProvenanceValidationError, match="integrity-audit source_dataset_id"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_rejects_wrong_source_dataset():
    fixture = _linked_audit_fixture(selection_source="different_ops_ds")
    with pytest.raises(ProvenanceValidationError, match="source_dataset_id"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_requires_complete_sampling_frame():
    fixture = _linked_audit_fixture(selection_artifacts=("A", "B"))
    with pytest.raises(ProvenanceValidationError, match="cover exactly"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_accepts_only_eligible_artifacts_in_frame():
    fixture = _linked_audit_fixture(
        audit_eligible_artifacts=("A", "B"),
        selection_artifacts=("A", "B"),
    )
    _validate_linked_fixture(fixture)


def test_audit_selection_linkage_requires_explicit_eligibility():
    fixture = _linked_audit_fixture(declare_audit_eligibility=False)
    with pytest.raises(ProvenanceValidationError, match="explicitly declare"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_rejects_missing_integrity_audit_record():
    fixture = _linked_audit_fixture(audit_artifacts=("B",))
    with pytest.raises(ProvenanceValidationError, match="artifact IDs"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_rejects_ordinary_label_mismatch():
    fixture = _linked_audit_fixture(ordinary_label=False)
    with pytest.raises(ProvenanceValidationError, match="ordinary audit label mismatch"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_rejects_gold_label_mismatch():
    fixture = _linked_audit_fixture(gold_label=False)
    with pytest.raises(ProvenanceValidationError, match="gold audit label mismatch"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_rejects_protocol_mismatch():
    fixture = _linked_audit_fixture(audit_protocol="different_protocol")
    with pytest.raises(ProvenanceValidationError, match="protocol mismatch"):
        _validate_linked_fixture(fixture)


def test_audit_selection_linkage_allows_episode_with_no_selected_audits():
    fixture = _linked_audit_fixture(selected=False, audit_artifacts=())
    _validate_linked_fixture(fixture)



def test_validate_dataset_accepts_audit_selection_trace():
    trace = _audit_selection_trace()
    manifest = _audit_selection_dataset_manifest()

    validate_dataset([trace], manifest)


def test_audit_selection_trace_rejects_sampling_frame_mismatch():
    trace = _audit_selection_trace(frame="different_frame")
    manifest = _audit_selection_dataset_manifest()

    with pytest.raises(ProvenanceValidationError):
        validate_dataset([trace], manifest)


def test_uniform_random_selection_requires_equal_probabilities():
    trace = _audit_selection_trace(probabilities=(0.2, 0.8))
    manifest = _audit_selection_dataset_manifest()

    with pytest.raises(StatisticalValidationError):
        validate_dataset([trace], manifest)


def test_uniform_random_selection_accepts_equal_probabilities():
    trace = _audit_selection_trace(probabilities=(0.4, 0.4))
    manifest = _audit_selection_dataset_manifest()

    validate_dataset([trace], manifest)


def test_uniform_random_probabilities_are_checked_within_each_episode():
    first = _audit_selection_trace(
        episode="e1", group="g1", probabilities=(0.2, 0.2)
    )
    second = _audit_selection_trace(
        episode="e2", group="g2", probabilities=(0.8, 0.8)
    )
    manifest = _audit_selection_dataset_manifest(
        episode_count=2,
        independent_group_count=2,
    )

    validate_dataset([first, second], manifest)


def test_covariate_dependent_selection_requires_pre_audit_covariates():
    trace = _audit_selection_trace()
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )

    with pytest.raises(ProvenanceValidationError):
        validate_dataset([trace], manifest)


def test_covariate_dependent_selection_accepts_recorded_covariates():
    trace = _audit_selection_trace(
        covariates=(
            {"risk_score": 0.8},
            {"risk_score": 0.2},
        )
    )
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )

    validate_dataset([trace], manifest)


def test_outcome_dependent_selection_is_representable_in_schema():
    trace = _audit_selection_trace()
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.OUTCOME_DEPENDENT,
    )

    validate_dataset([trace], manifest)


def test_audit_selection_traces_participate_in_group_split_isolation():
    train = _audit_selection_trace(episode="e1", group="shared_group")
    test = _audit_selection_trace(episode="e2", group="shared_group")

    with pytest.raises(StatisticalValidationError):
        validate_group_split_isolation(
            {"train": [train], "test": [test]}
        )


def test_audit_selection_probability_one_requires_selection():
    with pytest.raises(StatisticalValidationError, match="probability of 1"):
        AuditSelectionRecord(
            artifact_id="A",
            audit_selected=False,
            inclusion_probability=1.0,
        )


def test_covariate_dependent_selection_rejects_missing_pre_audit_provenance():
    trace = AuditSelectionTrace(
        metadata=_metadata(),
        sampling_frame_id="frame_v1",
        records=(
            AuditSelectionRecord(
                artifact_id="A", audit_selected=True, inclusion_probability=0.5,
                selection_covariates={"risk": 0.8},
            ),
            AuditSelectionRecord(
                artifact_id="B", audit_selected=False, inclusion_probability=0.5,
                selection_covariates={"risk": 0.2},
            ),
        ),
    )
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )
    with pytest.raises(ProvenanceValidationError, match="timestamp"):
        validate_dataset([trace], manifest)


def test_covariate_dependent_selection_rejects_post_audit_covariates():
    trace = AuditSelectionTrace(
        metadata=_metadata(),
        sampling_frame_id="frame_v1",
        records=(
            AuditSelectionRecord(
                artifact_id="A", audit_selected=True, inclusion_probability=0.5,
                selection_covariates={"risk": 0.8},
                covariates_observed_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
                covariate_observation_stage="after_audit",
                covariates_pre_audit=True,
                selection_timestamp=datetime(2026, 12, 9, tzinfo=timezone.utc),
            ),
            AuditSelectionRecord(
                artifact_id="B", audit_selected=False, inclusion_probability=0.5,
                selection_covariates={"risk": 0.2},
                covariates_observed_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
                covariate_observation_stage="pre_audit",
                covariates_pre_audit=True,
                selection_timestamp=datetime(2026, 12, 9, tzinfo=timezone.utc),
            ),
        ),
    )
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )
    with pytest.raises(ProvenanceValidationError, match="before audit selection"):
        validate_dataset([trace], manifest)


def test_covariate_dependent_selection_requires_explicit_pre_audit_attestation():
    trace = AuditSelectionTrace(
        metadata=_metadata(),
        sampling_frame_id="frame_v1",
        records=(
            AuditSelectionRecord(
                artifact_id="A", audit_selected=True, inclusion_probability=0.5,
                selection_covariates={"risk": 0.8},
                covariates_observed_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
                covariate_observation_stage="pre_audit",
                covariates_pre_audit=False,
                selection_timestamp=datetime(2026, 12, 9, tzinfo=timezone.utc),
            ),
            AuditSelectionRecord(
                artifact_id="B", audit_selected=False, inclusion_probability=0.5,
                selection_covariates={"risk": 0.2},
                covariates_observed_at=datetime(2026, 12, 8, tzinfo=timezone.utc),
                covariate_observation_stage="pre_audit",
                covariates_pre_audit=True,
                selection_timestamp=datetime(2026, 12, 9, tzinfo=timezone.utc),
            ),
        ),
    )
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )
    with pytest.raises(ProvenanceValidationError, match="explicit pre-audit confirmation"):
        validate_dataset([trace], manifest)


@pytest.mark.parametrize(
    "regime,design",
    [
        (AuditSelectionRegime.UNIFORM_RANDOM, AuditSamplingDesign.INDEPENDENT_BERNOULLI),
        (AuditSelectionRegime.COVARIATE_DEPENDENT, AuditSamplingDesign.INDEPENDENT_BERNOULLI),
    ],
)
def test_initial_selection_likelihood_accepts_supported_designs(regime, design):
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=regime,
        audit_sampling_design=design,
    )
    validate_audit_selection_likelihood_eligibility(manifest)


@pytest.mark.parametrize(
    "regime,design,match",
    [
        (
            AuditSelectionRegime.OUTCOME_DEPENDENT,
            AuditSamplingDesign.INDEPENDENT_BERNOULLI,
            "outcome-dependent",
        ),
        (
            AuditSelectionRegime.UNIFORM_RANDOM,
            AuditSamplingDesign.FIXED_SIZE_WITHOUT_REPLACEMENT,
            "independent Bernoulli",
        ),
        (
            AuditSelectionRegime.COVARIATE_DEPENDENT,
            AuditSamplingDesign.OTHER_DEPENDENT_DESIGN,
            "independent Bernoulli",
        ),
    ],
)
def test_initial_selection_likelihood_rejects_unsupported_designs(regime, design, match):
    manifest = _audit_selection_dataset_manifest(
        audit_selection_regime=regime,
        audit_sampling_design=design,
    )
    with pytest.raises(StatisticalValidationError, match=match):
        validate_audit_selection_likelihood_eligibility(manifest)
