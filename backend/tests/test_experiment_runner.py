
import asyncio

import pytest

from app.schemas import (
    AgentConfig,
    AgentResponse,
    AgentResult,
    EvidenceItem,
    ExperimentRequest,
    TaskConfig,
)
from app.services import experiment_runner


def create_experiment(agent_count=3):
    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%.",
            source="Financial report",
        ),
        EvidenceItem(
            id="E2",
            content="Operating cash flow decreased by 30%.",
            source="Financial report",
        ),
    ]

    task = TaskConfig(
        task_id="test-task",
        title="Financial analysis",
        question="What does the company's performance indicate?",
        options={
            "A": "Strong financial health",
            "B": "Declining business performance",
            "C": "Growth accompanied by rising financial risk",
            "D": "Stable financial performance",
        },
        gold_answer="C",
        evidence=evidence,
    )

    agents = [
        AgentConfig(
            agent_id=f"agent-{i}",
            evidence_ids=["E1", "E2"],
        )
        for i in range(1, agent_count + 1)
    ]

    return ExperimentRequest(
        task=task,
        mode="same",
        default_model="gpt-4o-mini",
        agents=agents,
    )


def create_success_result(agent_id, answer="C"):
    response = AgentResponse(
        answer=answer,
        confidence=0.85,
        rationale="Based on the assigned financial evidence.",
        claims=["Revenue increased", "Cash flow decreased"],
        evidence_used=["E1", "E2"],
        uncertainties=[],
    )

    return AgentResult(
        agent_id=agent_id,
        model="gpt-4o-mini",
        assigned_evidence_ids=["E1", "E2"],
        response=response,
        is_correct=None,
        status="success",
        latency_seconds=0.1,
        input_tokens=100,
        output_tokens=50,
        estimated_cost_usd=0.001,
    )


@pytest.mark.asyncio
async def test_experiment_runner_aggregates_results(monkeypatch):
    experiment = create_experiment(3)

    async def mock_run_single_agent(agent, experiment):
        return create_success_result(agent.agent_id)

    async def mock_save(*args, **kwargs):
        return None

    monkeypatch.setattr(
        experiment_runner,
        "run_single_agent",
        mock_run_single_agent,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_experiment",
        mock_save,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_agent_result",
        mock_save,
    )

    result = await experiment_runner.run_experiment(experiment)

    assert result.total_agents == 3
    assert result.successful_agents == 3
    assert result.failed_agents == 0
    assert result.correct_agents == 3
    assert result.accuracy == 1.0
    assert result.total_input_tokens == 300
    assert result.total_output_tokens == 150
    assert result.total_estimated_cost_usd == pytest.approx(0.003)


@pytest.mark.asyncio
async def test_experiment_runner_respects_concurrency_limit(monkeypatch):
    experiment = create_experiment(5)

    active_agents = 0
    maximum_active_agents = 0

    async def mock_run_single_agent(agent, experiment):
        nonlocal active_agents, maximum_active_agents

        active_agents += 1
        maximum_active_agents = max(
            maximum_active_agents,
            active_agents,
        )

        await asyncio.sleep(0.02)

        active_agents -= 1

        return create_success_result(agent.agent_id)

    async def mock_save(*args, **kwargs):
        return None

    monkeypatch.setattr(
        experiment_runner,
        "run_single_agent",
        mock_run_single_agent,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_experiment",
        mock_save,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_agent_result",
        mock_save,
    )
    monkeypatch.setattr(
        experiment_runner.settings,
        "MAX_CONCURRENT_AGENTS",
        2,
    )

    await experiment_runner.run_experiment(experiment)

    assert maximum_active_agents == 2


@pytest.mark.asyncio
async def test_experiment_runner_handles_partial_failure(monkeypatch):
    experiment = create_experiment(3)

    async def mock_run_single_agent(agent, experiment):
        if agent.agent_id == "agent-2":
            return AgentResult(
                agent_id=agent.agent_id,
                model="gpt-4o-mini",
                assigned_evidence_ids=["E1", "E2"],
                response=None,
                is_correct=None,
                status="failed",
                error="Simulated agent failure",
                latency_seconds=0.1,
                input_tokens=0,
                output_tokens=0,
                estimated_cost_usd=0.0,
            )

        return create_success_result(agent.agent_id)

    async def mock_save(*args, **kwargs):
        return None

    monkeypatch.setattr(
        experiment_runner,
        "run_single_agent",
        mock_run_single_agent,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_experiment",
        mock_save,
    )
    monkeypatch.setattr(
        experiment_runner,
        "save_agent_result",
        mock_save,
    )

    result = await experiment_runner.run_experiment(experiment)

    assert result.total_agents == 3
    assert result.successful_agents == 2
    assert result.failed_agents == 1
    assert result.correct_agents == 2
    assert result.accuracy == 1.0
