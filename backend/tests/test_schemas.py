
import pytest

from pydantic import ValidationError

from app.schemas import (
    EvidenceItem,
    TaskConfig,
    AgentConfig,
    ExperimentRequest,
)


def create_task():

    return TaskConfig(
        task_id="FIN-001",
        title="Financial Risk Assessment",
        question="What does the company's financial performance indicate?",

        options={
            "A": "Strong financial health",
            "B": "Declining business performance",
            "C": "Growth accompanied by rising financial risk",
            "D": "Stable financial performance",
        },

        gold_answer="C",

        evidence=[
            EvidenceItem(
                id="E1",
                content="Revenue increased by 20%."
            ),
            EvidenceItem(
                id="E2",
                content="Net profit increased by 5%."
            ),
            EvidenceItem(
                id="E3",
                content="Operating cash flow decreased by 30%."
            ),
            EvidenceItem(
                id="E4",
                content="Total debt increased by 35%."
            ),
            EvidenceItem(
                id="E5",
                content="Short-term liabilities increased by 25%."
            ),
        ]
    )


def test_valid_experiment():

    experiment = ExperimentRequest(
        task=create_task(),
        mode="same",
        default_model="gpt-4o-mini",

        agents=[
            AgentConfig(
                agent_id="Agent-1",
                evidence_ids=["E1", "E2"]
            ),
            AgentConfig(
                agent_id="Agent-2",
                evidence_ids=["E1", "E2", "E3"]
            ),
            AgentConfig(
                agent_id="Agent-3",
                evidence_ids=["E1", "E2", "E4"]
            ),
            AgentConfig(
                agent_id="Agent-4",
                evidence_ids=["E1", "E2", "E5"]
            ),
            AgentConfig(
                agent_id="Agent-5",
                evidence_ids=["E1", "E2", "E3", "E4", "E5"]
            ),
        ]
    )

    assert len(experiment.agents) == 5
    assert experiment.task.gold_answer == "C"


def test_invalid_gold_answer():

    task_data = create_task().model_dump()

    task_data["gold_answer"] = "Z"

    with pytest.raises(ValidationError):
        TaskConfig(**task_data)


def test_unknown_evidence():

    with pytest.raises(ValidationError):

        ExperimentRequest(
            task=create_task(),
            mode="same",
            agents=[
                AgentConfig(
                    agent_id="Agent-1",
                    evidence_ids=["E999"]
                ),
                AgentConfig(
                    agent_id="Agent-2",
                    evidence_ids=["E1"]
                )
            ]
        )


def test_duplicate_agent_ids():

    with pytest.raises(ValidationError):

        ExperimentRequest(
            task=create_task(),
            agents=[
                AgentConfig(
                    agent_id="Agent-1",
                    evidence_ids=["E1"]
                ),
                AgentConfig(
                    agent_id="Agent-1",
                    evidence_ids=["E2"]
                )
            ]
        )
