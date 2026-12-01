
import pytest

from app.database import initialize_database, get_experiment
from app.database import save_experiment, save_agent_result

from app.schemas import (
    EvidenceItem,
    TaskConfig,
    AgentConfig,
    ExperimentRequest,
    AgentResponse,
    AgentResult,
)


@pytest.mark.asyncio
async def test_database_storage(tmp_path, monkeypatch):

    import app.database as database

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test.db"
    )

    await initialize_database()

    task = TaskConfig(
        task_id="FIN-001",
        title="Financial Risk Assessment",
        question="What does the financial performance indicate?",
        options={
            "A": "Strong financial health",
            "B": "Declining performance",
            "C": "Growth with rising financial risk",
        },
        gold_answer="C",
        evidence=[
            EvidenceItem(
                id="E1",
                content="Revenue increased by 20%."
            )
        ]
    )

    experiment = ExperimentRequest(
        task=task,
        mode="same",
        agents=[
            AgentConfig(
                agent_id="Agent-1",
                evidence_ids=["E1"]
            ),
            AgentConfig(
                agent_id="Agent-2",
                evidence_ids=["E1"]
            )
        ]
    )

    experiment_id = "EXP-001"

    await save_experiment(
        experiment_id,
        experiment
    )

    result = AgentResult(
        agent_id="Agent-1",
        model="gpt-4o-mini",
        assigned_evidence_ids=["E1"],
        response=AgentResponse(
            answer="C",
            confidence=0.85,
            rationale="The financial indicators suggest increased risk.",
            evidence_used=["E1"]
        ),
        is_correct=True,
        status="success",
        latency_seconds=1.2,
        input_tokens=100,
        output_tokens=50,
        estimated_cost_usd=0.0001
    )

    await save_agent_result(
        experiment_id,
        result
    )

    stored = await get_experiment(experiment_id)

    assert stored is not None
    assert stored["experiment"]["id"] == experiment_id
    assert len(stored["agent_runs"]) == 1
    assert stored["agent_runs"][0]["agent_id"] == "Agent-1"
    assert stored["agent_runs"][0]["is_correct"] == 1


@pytest.mark.asyncio
async def test_missing_experiment(tmp_path, monkeypatch):

    import app.database as database

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test_missing.db"
    )

    await initialize_database()

    result = await get_experiment(
        "NON-EXISTENT"
    )

    assert result is None
