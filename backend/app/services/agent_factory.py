
import time

from app.schemas import AgentResult
from app.services.llm_service import generate_agent_response


def resolve_model(agent, experiment):
    """
    Select the model assigned to an agent.
    Same-model experiments use the default model.
    Heterogeneous experiments use the agent-specific model
    when one is configured.
    """

    if experiment.mode == "same":
        return experiment.default_model

    return agent.model or experiment.default_model


async def run_single_agent(agent, experiment):
    """
    Execute one independent agent.

    Each agent receives only its assigned evidence.
    No other agent's response is shared.
    """

    model = resolve_model(agent, experiment)

    evidence_map = {
        item.id: item
        for item in experiment.task.evidence
    }

    assigned_evidence = [
        evidence_map[evidence_id]
        for evidence_id in agent.evidence_ids
    ]

    start_time = time.perf_counter()

    try:
        output = await generate_agent_response(
            model=model,
            question=experiment.task.question,
            options=experiment.task.options,
            evidence=assigned_evidence,
        )

        latency = time.perf_counter() - start_time

        return AgentResult(
            agent_id=agent.agent_id,
            model=model,
            assigned_evidence_ids=agent.evidence_ids,
            response=output.response,
            is_correct=(
                output.response.answer
                == experiment.task.gold_answer
            ),
            status="success",
            latency_seconds=latency,
            input_tokens=output.input_tokens,
            output_tokens=output.output_tokens,
            estimated_cost_usd=output.estimated_cost_usd,
        )

    except Exception as error:
        latency = time.perf_counter() - start_time

        return AgentResult(
            agent_id=agent.agent_id,
            model=model,
            assigned_evidence_ids=agent.evidence_ids,
            response=None,
            is_correct=None,
            status="failed",
            error=str(error),
            latency_seconds=latency,
            input_tokens=0,
            output_tokens=0,
            estimated_cost_usd=0.0,
        )
