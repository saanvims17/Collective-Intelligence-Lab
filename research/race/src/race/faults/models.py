"""Typed fault scenarios, agent observations, and oracle-only labels."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping


class FaultType(StrEnum):
    REQUIREMENTS_CORRUPTION = "requirements_corruption"
    RETRIEVAL_CONTAMINATION = "retrieval_contamination"
    PLANNING_ERROR = "planning_error"
    SCHEMA_ERROR = "schema_error"
    CODE_GENERATION_DEFECT = "code_generation_defect"
    TOOL_OUTPUT_CORRUPTION = "tool_output_corruption"
    TEST_ORACLE_DEFECT = "test_oracle_defect"
    EXECUTION_STATE_DRIFT = "execution_state_drift"


FAULT_STAGE: dict[FaultType, str] = {
    FaultType.REQUIREMENTS_CORRUPTION: "requirements",
    FaultType.RETRIEVAL_CONTAMINATION: "retrieval",
    FaultType.PLANNING_ERROR: "planning",
    FaultType.SCHEMA_ERROR: "schema",
    FaultType.CODE_GENERATION_DEFECT: "code_generation",
    FaultType.TOOL_OUTPUT_CORRUPTION: "tool_execution",
    FaultType.TEST_ORACLE_DEFECT: "testing",
    FaultType.EXECUTION_STATE_DRIFT: "execution",
}


class FaultInjectionError(ValueError):
    """Raised when a requested fault cannot be applied to a workflow."""


@dataclass(frozen=True)
class AgentArtifactView:
    artifact_id: str
    stage: str
    payload: str
    dependencies: tuple[str, ...]


@dataclass(frozen=True)
class ExperimentManifest:
    task_id: str
    seed: int
    injected_faults: tuple[tuple[str, str], ...]
    directly_corrupted_artifact_ids: tuple[str, ...]
    potentially_affected_artifact_ids: tuple[str, ...]


@dataclass(frozen=True)
class OracleLabels:
    """Evaluator-only truth. Never include this object in agent-facing prompts."""
    directly_corrupted_artifact_ids: frozenset[str]
    actually_invalid_artifact_ids: frozenset[str]


@dataclass(frozen=True)
class ExperimentRecord:
    """Three isolated views: agent-visible state, manifest, and evaluator labels."""
    agent_view: Mapping[str, AgentArtifactView]
    manifest: ExperimentManifest
    oracle: OracleLabels
