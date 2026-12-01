
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 1. TYPE DEFINITIONS
# ============================================================

AnswerOption = Literal["A", "B", "C", "D"]


# ============================================================
# 2. AGENT CLAIM
# ============================================================

class AgentClaim(BaseModel):
    """
    An individual claim made by an agent.

    Each claim should be traceable to the evidence
    available to that agent.
    """

    model_config = ConfigDict(extra="forbid")

    claim_text: str = Field(
        min_length=1,
        description="An explicit factual or inferential claim.",
    )

    supporting_evidence_ids: list[str] = Field(
        default_factory=list,
        description="Evidence IDs used to support this claim.",
    )


# ============================================================
# 3. AGENT REASONING RESPONSE
# ============================================================

class AgentReasoningResponse(BaseModel):
    """
    Structured response generated independently by an LLM agent.

    This schema contains only the agent-generated reasoning
    and decision, not system-generated metadata.
    """

    model_config = ConfigDict(extra="forbid")

    answer: AnswerOption = Field(
        description="Selected answer option: A, B, C or D.",
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Agent's confidence in its selected answer.",
    )

    reasoning: str = Field(
        min_length=1,
        description="Explanation supporting the selected answer.",
    )

    claims: list[AgentClaim] = Field(
        default_factory=list,
        description="Explicit claims made during reasoning.",
    )

    uncertainty: str = Field(
        default="",
        description="Limitations, missing information or uncertainty.",
    )


# ============================================================
# 4. COMPLETE AGENT RUN RESULT
# ============================================================

class AgentRunResult(BaseModel):
    """
    Complete record of one agent's execution.

    Combines the LLM-generated response with metadata
    collected by the CIL execution system.
    """

    model_config = ConfigDict(extra="forbid")

    agent_id: str

    assigned_evidence_ids: list[str]

    response: AgentReasoningResponse

    model: str

    input_tokens: int = Field(
        default=0,
        ge=0,
    )

    output_tokens: int = Field(
        default=0,
        ge=0,
    )

    estimated_cost: float | None = Field(
        default=None,
        ge=0,
    )

    latency_seconds: float = Field(
        default=0.0,
        ge=0,
    )


# ============================================================
# 5. MULTI-AGENT EXPERIMENT RESULT
# ============================================================

class MultiAgentExperimentResult(BaseModel):
    """
    Container for all independent agent results
    belonging to one experiment.
    """

    model_config = ConfigDict(extra="forbid")

    experiment_id: str

    task_id: str

    experiment_name: str

    execution_mode: Literal[
        "independent",
        "communicating",
    ]

    agents: list[AgentRunResult]

    total_input_tokens: int = Field(
        default=0,
        ge=0,
    )

    total_output_tokens: int = Field(
        default=0,
        ge=0,
    )

    total_estimated_cost: float | None = Field(
        default=None,
        ge=0,
    )
