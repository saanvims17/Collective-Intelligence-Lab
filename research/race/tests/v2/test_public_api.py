"""Regression tests for the supported RACE v2 package-level API."""


def test_trace_schema_types_and_validators_are_exported_from_package():
    from race import v2

    public_names = (
        "ActionAssignmentRegime",
        "ArtifactObservation",
        "AuditArtifactRecord",
        "AuditSamplingDesign",
        "AuditSelectionRecord",
        "AuditSelectionRegime",
        "AuditSelectionTrace",
        "AuditSelectionUnit",
        "ArtifactAuditValidityEstimate",
        "AuditValidityEstimationResult",
        "estimate_audit_validity_probabilities",
        "AuditMethodEstimate",
        "ArtifactAuditMethodComparison",
        "AuditValidityMethodComparisonResult",
        "compare_audit_validity_estimators",
        "AuditSelectionSimulationConfig",
        "AuditSelectionSimulationResult",
        "AuditSelectionSimulationTruth",
        "AuditSelectionSimulationTruthRecord",
        "generate_audit_selection_dataset",
        "AuditSelectionCalibrationArtifactResult",
        "AuditSelectionCalibrationConfig",
        "AuditSelectionCalibrationEstimate",
        "AuditSelectionCalibrationReplicationResult",
        "AuditSelectionCalibrationRun",
        "AuditSelectionCalibrationScenario",
        "default_audit_selection_calibration_scenarios",
        "run_audit_selection_calibration",
        "CalibrationTrace",
        "ContextObservationMode",
        "DatasetManifest",
        "DatasetRole",
        "EpisodeMetadata",
        "IntegrityAuditTrace",
        "IntegrityLabelSource",
        "MissingnessMechanism",
        "OperationalTrace",
        "RecoveryActionRecord",
        "TraceValidationError",
        "StructuralValidationError",
        "SemanticValidationError",
        "StatisticalValidationError",
        "ProvenanceValidationError",
        "validate_operational_trace",
        "validate_calibration_trace",
        "validate_integrity_audit",
        "validate_dataset_manifest",
        "validate_dataset",
        "validate_group_split_isolation",
        "validate_audit_selection_linkage",
    )

    for name in public_names:
        assert hasattr(v2, name), name
        assert name in v2.__all__
