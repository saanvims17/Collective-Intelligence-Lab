
import asyncio
import json
from pathlib import Path

from app.config import settings
from app.services.evidence_distributor import EvidenceDistributor
from app.services.experiment_3_0_config import (
    EXPERIMENT_NAME,
    TASK_ID,
    QUESTION,
    OPTIONS,
    EVIDENCE_POOL,
    AGENT_CONFIGS,
    REFERENCE_ANSWER,
)
from app.services.multi_agent_runner import run_experiment_3_0


async def main():

    print("\n" + "=" * 65)
    print(EXPERIMENT_NAME)
    print("=" * 65)

    # 1. Distribute evidence among independent agents.
    distributor = EvidenceDistributor(
        evidence_pool=EVIDENCE_POOL,
        agent_configs=AGENT_CONFIGS,
    )

    distributed_agents = distributor.distribute()

    print("\nEvidence Distribution:")
    print(
        json.dumps(
            distributor.get_distribution_summary(),
            indent=4,
        )
    )

    # 2. Execute independent agents.
    model = settings.DEFAULT_MODEL

    print(f"\nModel: {model}")
    print(f"Number of agents: {len(distributed_agents)}")
    print("\nStarting independent agent execution...\n")

    result = await run_experiment_3_0(
        question=QUESTION,
        options=OPTIONS,
        distributed_agents=distributed_agents,
        model=model,
        task_id=TASK_ID,
    )

    # 3. Evaluate answers against the reference answer.
    # The reference answer is used only after all agents finish.
    correct_agents = 0

    for agent in result.agents:
        if agent.response.answer == REFERENCE_ANSWER:
            correct_agents += 1

    # 4. Display individual agent results.
    print("\n" + "=" * 65)
    print("INDIVIDUAL AGENT RESULTS")
    print("=" * 65)

    for agent in result.agents:

        print(f"\n{agent.agent_id}")
        print("-" * 40)

        print(f"Model: {agent.model}")
        print(f"Assigned evidence: {agent.assigned_evidence_ids}")
        print(f"Answer: {agent.response.answer}")
        print(f"Confidence: {agent.response.confidence}")
        print(f"Correct: {agent.response.answer == REFERENCE_ANSWER}")
        print(f"Reasoning: {agent.response.reasoning}")
        print(f"Uncertainty: {agent.response.uncertainty}")

        print("\nClaims:")

        for claim in agent.response.claims:
            print(f"- {claim.claim_text}")
            print(
                f"  Evidence: {claim.supporting_evidence_ids}"
            )

        print(f"\nInput tokens: {agent.input_tokens}")
        print(f"Output tokens: {agent.output_tokens}")
        print(f"Estimated cost: {agent.estimated_cost}")
        print(f"Latency: {agent.latency_seconds:.2f}s")

    # 5. Calculate experiment-level metrics.
    total_agents = len(result.agents)

    accuracy = (
        correct_agents / total_agents
        if total_agents
        else 0.0
    )

    print("\n" + "=" * 65)
    print("EXPERIMENT SUMMARY")
    print("=" * 65)

    print(f"Experiment ID: {result.experiment_id}")
    print(f"Agents: {total_agents}")
    print(f"Correct agents: {correct_agents}")
    print(f"Individual accuracy: {accuracy:.2%}")
    print(f"Input tokens: {result.total_input_tokens}")
    print(f"Output tokens: {result.total_output_tokens}")
    print(f"Estimated cost: ${result.total_estimated_cost or 0:.8f}")

    # 6. Save complete experiment results.
    output_data = result.model_dump(mode="json")

    # Store evaluation information separately from agent outputs.
    output_data["evaluation"] = {
        "reference_answer": REFERENCE_ANSWER,
        "correct_agents": correct_agents,
        "individual_accuracy": accuracy,
    }

    output_directory = Path("data")
    output_directory.mkdir(parents=True, exist_ok=True)

    output_path = (
        output_directory
        / "experiment_3_0_independent_results.json"
    )

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            output_data,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print(f"\nResults saved to: {output_path}")
    print("\nExperiment 3.0 execution completed.")


if __name__ == "__main__":
    asyncio.run(main())
