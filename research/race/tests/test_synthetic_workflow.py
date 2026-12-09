from __future__ import annotations

import pytest

from race.experiments.workflow import (
    DependencyEdge,
    SyntheticWorkflow,
    WorkflowArtifact,
    build_synthetic_workflow,
)


def test_workflow_graph_rejects_cycles():
    artifacts = {
        "a": WorkflowArtifact("a", "one", "A"),
        "b": WorkflowArtifact("b", "two", "B"),
    }
    with pytest.raises(ValueError, match="acyclic"):
        SyntheticWorkflow(
            task_id="cycle",
            seed=1,
            artifacts=artifacts,
            edges=(
                DependencyEdge("a", "b", True),
                DependencyEdge("b", "a", True),
            ),
        )


def test_descendants_can_be_queried_with_or_without_semantic_propagation():
    workflow = build_synthetic_workflow(12)
    all_descendants = workflow.descendants(["tool_output"])
    invalidity_descendants = workflow.descendants(
        ["tool_output"], propagation_only=True
    )
    assert "verification_report" in all_descendants
    assert "verification_report" not in invalidity_descendants
