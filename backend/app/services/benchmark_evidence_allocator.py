
from app.services.evidence_distributor import AgentEvidenceConfig


def build_task_conditions(
    task: dict,
    trial_number: int = 1,
) -> dict[str, list[AgentEvidenceConfig]]:
    """
    Generate controlled evidence-allocation conditions.

    Condition A: One agent receives all evidence.
    Condition B: Three agents receive identical full evidence.
    Condition C: Three agents receive overlapping, diverse evidence.

    In Condition C, the evidence item shared by all agents rotates
    across trials to reduce evidence-position bias.

    Trial numbers are 1-indexed.
    """

    task_id = task["task_id"]
    evidence = task["evidence"]

    if len(evidence) != 4:
        raise ValueError(
            f"{task_id}: This allocation design requires exactly "
            "four evidence items."
        )

    if trial_number < 1:
        raise ValueError("trial_number must be at least 1.")

    evidence_ids = [item["id"] for item in evidence]

    if len(evidence_ids) != len(set(evidence_ids)):
        raise ValueError(
            f"{task_id}: Duplicate evidence IDs detected."
        )

    all_evidence = evidence_ids

    # Conditions A and B remain unchanged across trials.
    condition_a = [
        AgentEvidenceConfig(
            agent_id=f"{task_id}-T{trial_number}-A1",
            evidence_ids=all_evidence,
        )
    ]

    condition_b = [
        AgentEvidenceConfig(
            agent_id=f"{task_id}-T{trial_number}-B{i}",
            evidence_ids=all_evidence,
        )
        for i in range(1, 4)
    ]

    # Rotate the evidence item shared by all three agents.
    shared_index = (trial_number - 1) % len(evidence_ids)
    shared_item = evidence_ids[shared_index]

    remaining_items = [
        item_id
        for item_id in evidence_ids
        if item_id != shared_item
    ]

    # Each agent receives the shared item and two other items.
    condition_c = [
        AgentEvidenceConfig(
            agent_id=f"{task_id}-T{trial_number}-C1",
            evidence_ids=[
                shared_item,
                remaining_items[0],
                remaining_items[1],
            ],
        ),
        AgentEvidenceConfig(
            agent_id=f"{task_id}-T{trial_number}-C2",
            evidence_ids=[
                shared_item,
                remaining_items[0],
                remaining_items[2],
            ],
        ),
        AgentEvidenceConfig(
            agent_id=f"{task_id}-T{trial_number}-C3",
            evidence_ids=[
                shared_item,
                remaining_items[1],
                remaining_items[2],
            ],
        ),
    ]

    conditions = {
        "A_single_agent_full_evidence": condition_a,
        "B_three_agents_identical_evidence": condition_b,
        "C_three_agents_diverse_evidence": condition_c,
    }

    validate_condition_coverage(
        conditions=conditions,
        all_evidence_ids=all_evidence,
        task_id=task_id,
    )

    validate_diverse_allocation(
        agents=condition_c,
        shared_item=shared_item,
        all_evidence_ids=all_evidence,
        task_id=task_id,
    )

    return conditions


def validate_diverse_allocation(
    agents: list[AgentEvidenceConfig],
    shared_item: str,
    all_evidence_ids: list[str],
    task_id: str,
) -> None:
    """Validate the intended overlapping evidence structure."""

    if len(agents) != 3:
        raise ValueError(f"{task_id}: Condition C requires three agents.")

    for agent in agents:
        if len(agent.evidence_ids) != 3:
            raise ValueError(
                f"{task_id}: Each diverse agent must receive "
                "exactly three evidence items."
            )

        if shared_item not in agent.evidence_ids:
            raise ValueError(
                f"{task_id}: Shared evidence missing from {agent.agent_id}."
            )

    assigned_union = set().union(
        *(set(agent.evidence_ids) for agent in agents)
    )

    if assigned_union != set(all_evidence_ids):
        raise ValueError(
            f"{task_id}: Diverse agents do not collectively cover "
            "all evidence."
        )

    shared_by_all = set(agents[0].evidence_ids)

    for agent in agents[1:]:
        shared_by_all &= set(agent.evidence_ids)

    if shared_by_all != {shared_item}:
        raise ValueError(
            f"{task_id}: Expected exactly one shared evidence item."
        )


def validate_condition_coverage(
    conditions: dict,
    all_evidence_ids: list[str],
    task_id: str,
) -> None:
    """Validate evidence assignments and coverage."""

    available_ids = set(all_evidence_ids)

    for condition_name, agents in conditions.items():

        if not agents:
            raise ValueError(
                f"{task_id}: {condition_name} has no agents."
            )

        agent_ids = [agent.agent_id for agent in agents]

        if len(agent_ids) != len(set(agent_ids)):
            raise ValueError(
                f"{task_id}: Duplicate agent IDs in {condition_name}."
            )

        distributed_ids = set()

        for agent in agents:

            assigned_ids = set(agent.evidence_ids)

            if not assigned_ids:
                raise ValueError(
                    f"{task_id}: {agent.agent_id} has no evidence."
                )

            unknown_ids = assigned_ids - available_ids

            if unknown_ids:
                raise ValueError(
                    f"{task_id}: {agent.agent_id} has unknown evidence: "
                    f"{sorted(unknown_ids)}"
                )

            if len(agent.evidence_ids) != len(assigned_ids):
                raise ValueError(
                    f"{task_id}: {agent.agent_id} has duplicate evidence."
                )

            distributed_ids.update(assigned_ids)

        missing_ids = available_ids - distributed_ids

        if missing_ids:
            raise ValueError(
                f"{task_id}: {condition_name} does not distribute "
                f"all evidence: {sorted(missing_ids)}"
            )


def get_condition_summary(conditions: dict) -> dict:
    """Produce a readable summary of evidence allocation."""

    return {
        condition_name: {
            "total_agents": len(agents),
            "agents": [
                {
                    "agent_id": agent.agent_id,
                    "evidence_ids": agent.evidence_ids,
                    "evidence_count": len(agent.evidence_ids),
                }
                for agent in agents
            ],
        }
        for condition_name, agents in conditions.items()
    }
