
import asyncio
import uuid

from app.config import settings
from app.database import save_experiment, save_agent_result
from app.schemas import ExperimentResult
from app.services.agent_factory import run_single_agent
from app.services.evaluator import evaluate_agent_results


async def run_experiment(experiment):
    """
    Orchestrate an experiment containing multiple independent agents.

    Agents execute concurrently, subject to the configured concurrency
    limit. Their results are evaluated and persisted after execution.
    """

    experiment_id = str(uuid.uuid4())

    # Persist the experiment configuration before execution.
    await save_experiment(
        experiment_id=experiment_id,
        experiment=experiment,
    )

    # Limit the number of agents executing simultaneously.
    max_concurrent = max(1, settings.MAX_CONCURRENT_AGENTS)
    semaphore = asyncio.Semaphore(max_concurrent)

    async def execute_agent(agent):
        async with semaphore:
            return await run_single_agent(agent, experiment)

    # Execute all agents concurrently.
    results = await asyncio.gather(
        *(execute_agent(agent) for agent in experiment.agents)
    )

    # Evaluate responses against the ground truth.
    metrics = evaluate_agent_results(
        results,
        experiment.task.gold_answer,
    )

    # Persist individual agent results.
    for result in results:
        await save_agent_result(
            experiment_id=experiment_id,
            result=result,
        )

    # Aggregate resource usage.
    total_input_tokens = sum(
        result.input_tokens or 0 for result in results
    )

    total_output_tokens = sum(
        result.output_tokens or 0 for result in results
    )

    total_estimated_cost = sum(
        result.estimated_cost_usd or 0.0 for result in results
    )

    return ExperimentResult(
        experiment_id=experiment_id,
        task_id=experiment.task.task_id,
        mode=experiment.mode,
        total_agents=len(results),
        successful_agents=metrics["successful_agents"],
        failed_agents=metrics["failed_agents"],
        correct_agents=metrics["correct_agents"],
        accuracy=metrics["accuracy"],
        results=results,
        total_input_tokens=total_input_tokens,
        total_output_tokens=total_output_tokens,
        total_estimated_cost_usd=total_estimated_cost,
    )
