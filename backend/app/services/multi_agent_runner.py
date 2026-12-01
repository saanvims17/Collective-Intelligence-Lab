
import asyncio
import json
import time
import uuid
import os

from dotenv import load_dotenv
from litellm import acompletion, completion_cost

from app.config import settings, ENV_FILE
from app.services.evidence_distributor import DistributedAgentEvidence
from app.services.multi_agent_schemas import (
    AgentReasoningResponse,
    AgentRunResult,
    MultiAgentExperimentResult,
)


# ---------------------------------------------------------
# ENVIRONMENT CONFIGURATION
# ---------------------------------------------------------

load_dotenv(ENV_FILE)

if settings.OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY

if settings.GEMINI_API_KEY:
    os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY


# ---------------------------------------------------------
# DEFAULT SYSTEM PROMPT
# ---------------------------------------------------------

SYSTEM_PROMPT = """
You are an independent analytical agent participating in a
controlled multi-agent research experiment.

Your task is to answer the question using ONLY the evidence
items explicitly assigned to you.

Rules:
1. Analyze only the evidence provided in your input.
2. Do not assume access to missing evidence.
3. Do not invent facts, statistics, or evidence.
4. Do not communicate with other agents.
5. Do not assume what other agents may have received.
6. Distinguish observed facts from your own inferences.
7. Your confidence must reflect the strength and completeness
   of the evidence available to you.
8. Explicitly describe important limitations or uncertainties.
9. Cite only evidence IDs assigned to you.
10. Do not reveal private chain-of-thought reasoning.
    Provide a concise explanation of your conclusion.

Return a JSON object with exactly these fields:

{
    "answer": "A",
    "confidence": 0.75,
    "reasoning": "Concise explanation of the answer.",
    "claims": [
        {
            "claim_text": "A factual or inferential claim.",
            "supporting_evidence_ids": ["E1"]
        }
    ],
    "uncertainty": "Important limitations or missing information."
}
"""


# ---------------------------------------------------------
# PROMPT CONSTRUCTION
# ---------------------------------------------------------

def build_multi_agent_prompt(
    question: str,
    options: dict[str, str],
    assigned_evidence: list,
) -> str:
    """
    Construct the user prompt using only an agent's
    individually assigned evidence.
    """

    evidence_payload = [
        {
            "id": item.id,
            "text": item.text,
        }
        for item in assigned_evidence
    ]

    return f"""
Question:
{question}

Available answer options:
{json.dumps(options, indent=2)}

Evidence assigned to you:
{json.dumps(evidence_payload, indent=2)}

Evaluate the available evidence independently.

Return only the requested JSON object.
"""


# ---------------------------------------------------------
# INDEPENDENT AGENT EXECUTION
# ---------------------------------------------------------

async def run_independent_agent(
    agent: DistributedAgentEvidence,
    question: str,
    options: dict[str, str],
    model: str,
    temperature: float = 0.2,
    system_prompt: str = SYSTEM_PROMPT,
) -> AgentRunResult:
    """
    Execute one independent agent using its assigned evidence.

    The system prompt can be customized for controlled
    experimental conditions.

    No other agent's response or the reference answer is supplied.
    """

    if not model:
        raise ValueError("An LLM model must be specified.")

    if not 0.0 <= temperature <= 2.0:
        raise ValueError(
            "Temperature must be between 0.0 and 2.0."
        )

    if not system_prompt or not system_prompt.strip():
        raise ValueError(
            "A non-empty system prompt must be specified."
        )

    user_prompt = build_multi_agent_prompt(
        question=question,
        options=options,
        assigned_evidence=agent.evidence,
    )

    assigned_ids = set(agent.assigned_evidence_ids)

    start_time = time.perf_counter()

    completion = await acompletion(
        model=model,
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        response_format={"type": "json_object"},
        temperature=temperature,
        timeout=settings.REQUEST_TIMEOUT,
    )

    latency = time.perf_counter() - start_time

    content = completion.choices[0].message.content

    if not content:
        raise ValueError(
            f"{agent.agent_id} returned an empty response."
        )

    try:
        response_data = json.loads(content)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{agent.agent_id} returned invalid JSON."
        ) from exc

    response = AgentReasoningResponse.model_validate(
        response_data
    )

    if response.answer not in options:
        raise ValueError(
            f"{agent.agent_id} returned an invalid answer: "
            f"{response.answer}"
        )

    # Validate evidence references.
    for claim in response.claims:

        invalid_ids = (
            set(claim.supporting_evidence_ids) - assigned_ids
        )

        if invalid_ids:
            raise ValueError(
                f"{agent.agent_id} cited unassigned evidence: "
                f"{sorted(invalid_ids)}"
            )

    usage = completion.usage

    input_tokens = (
        usage.prompt_tokens if usage else 0
    )

    output_tokens = (
        usage.completion_tokens if usage else 0
    )

    estimated_cost = None

    try:
        estimated_cost = float(
            completion_cost(completion)
        )

    except Exception:
        pass

    return AgentRunResult(
        agent_id=agent.agent_id,
        assigned_evidence_ids=agent.assigned_evidence_ids,
        response=response,
        model=model,
        input_tokens=input_tokens or 0,
        output_tokens=output_tokens or 0,
        estimated_cost=estimated_cost,
        latency_seconds=latency,
    )


# ---------------------------------------------------------
# MULTI-AGENT EXPERIMENT EXECUTION
# ---------------------------------------------------------

async def run_experiment_3_0(
    question: str,
    options: dict[str, str],
    distributed_agents: list[DistributedAgentEvidence],
    model: str,
    task_id: str,
    temperature: float = 0.2,
    system_prompt: str = SYSTEM_PROMPT,
) -> MultiAgentExperimentResult:
    """
    Run all agents independently and concurrently.

    Agents receive identical instructions and model settings,
    but potentially different evidence subsets.

    A custom system prompt can be supplied for experimental
    conditions without modifying the default prompt.

    No voting, consensus, or inter-agent communication occurs.
    """

    if not distributed_agents:
        raise ValueError(
            "At least one agent is required."
        )

    if not 0.0 <= temperature <= 2.0:
        raise ValueError(
            "Temperature must be between 0.0 and 2.0."
        )

    if not system_prompt or not system_prompt.strip():
        raise ValueError(
            "A non-empty system prompt must be specified."
        )

    results = await asyncio.gather(
        *[
            run_independent_agent(
                agent=agent,
                question=question,
                options=options,
                model=model,
                temperature=temperature,
                system_prompt=system_prompt,
            )
            for agent in distributed_agents
        ]
    )

    return MultiAgentExperimentResult(
        experiment_id=str(uuid.uuid4()),
        task_id=task_id,
        experiment_name=(
            "Independent Evidence-Diverse Reasoning"
        ),
        execution_mode="independent",
        agents=results,
        total_input_tokens=sum(
            result.input_tokens
            for result in results
        ),
        total_output_tokens=sum(
            result.output_tokens
            for result in results
        ),
        total_estimated_cost=(
            sum(
                result.estimated_cost
                for result in results
                if result.estimated_cost is not None
            )
            if all(
                result.estimated_cost is not None
                for result in results
            )
            else None
        ),
    )
