
from typing import Literal

from pydantic import BaseModel, Field, model_validator


# ==================================================
# 1. EVIDENCE MODEL
# ==================================================

class EvidenceItem(BaseModel):
    id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    source: str = "provided"


# ==================================================
# 2. TASK CONFIGURATION
# ==================================================

class TaskConfig(BaseModel):
    task_id: str
    title: str
    question: str

    # Available answer labels and their descriptions.
    options: dict[str, str]

    # Ground truth is used only by the evaluator.
    gold_answer: str

    evidence: list[EvidenceItem]

    @model_validator(mode="after")
    def validate_task(self):

        if not self.options:
            raise ValueError("Task must contain answer options.")

        if self.gold_answer not in self.options:
            raise ValueError(
                "Gold answer must match one of the option labels."
            )

        evidence_ids = [item.id for item in self.evidence]

        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique.")

        return self


# ==================================================
# 3. AGENT CONFIGURATION
# ==================================================

class AgentConfig(BaseModel):
    agent_id: str

    # If None, the experiment's default model is used.
    model: str | None = None

    # Evidence IDs assigned to this agent.
    evidence_ids: list[str]


# ==================================================
# 4. EXPERIMENT CONFIGURATION
# ==================================================

class ExperimentRequest(BaseModel):

    task: TaskConfig

    mode: Literal["same", "heterogeneous"] = "same"

    default_model: str = "gpt-4o-mini"

    agents: list[AgentConfig] = Field(
        min_length=2,
        max_length=10
    )

    seed: int = 42

    @model_validator(mode="after")
    def validate_experiment(self):

        # Check unique agent IDs.
        agent_ids = [
            agent.agent_id for agent in self.agents
        ]

        if len(agent_ids) != len(set(agent_ids)):
            raise ValueError("Agent IDs must be unique.")

        # Check that all assigned evidence exists.
        available_evidence = {
            item.id for item in self.task.evidence
        }

        for agent in self.agents:

            unknown_ids = (
                set(agent.evidence_ids) - available_evidence
            )

            if unknown_ids:
                raise ValueError(
                    f"Agent {agent.agent_id} references "
                    f"unknown evidence: {unknown_ids}"
                )

        # Same-model experiments use one model.
        if self.mode == "same":

            for agent in self.agents:
                if agent.model is not None:
                    if agent.model != self.default_model:
                        raise ValueError(
                            "All agents in same-model mode "
                            "must use the default model."
                        )

        return self


# ==================================================
# 5. STRUCTURED AGENT RESPONSE
# ==================================================

class AgentResponse(BaseModel):

    answer: str

    confidence: float = Field(
        ge=0.0,
        le=1.0
    )

    rationale: str

    claims: list[str] = Field(
        default_factory=list
    )

    evidence_used: list[str] = Field(
        default_factory=list
    )

    uncertainties: list[str] = Field(
        default_factory=list
    )
# ==================================================
# 6. EVIDENCE-GROUNDED CLAIM ASSESSMENT
# ==================================================

class ClaimAssessment(BaseModel):

    claim: str = Field(min_length=1)

    verdict: Literal[
        "supported",
        "contradicted",
        "insufficient"
    ]

    supporting_evidence_ids: list[str] = Field(
        default_factory=list
    )

    contradicting_evidence_ids: list[str] = Field(
        default_factory=list
    )

    explanation: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_evidence_references(self):

        supporting = set(self.supporting_evidence_ids)
        contradicting = set(self.contradicting_evidence_ids)

        # Evidence IDs must be unique.
        if len(supporting) != len(self.supporting_evidence_ids):
            raise ValueError(
                "Supporting evidence IDs must be unique."
            )

        if len(contradicting) != len(self.contradicting_evidence_ids):
            raise ValueError(
                "Contradicting evidence IDs must be unique."
            )

        # The same evidence cannot be classified as both
        # supporting and contradicting the same claim.
        overlap = supporting & contradicting

        if overlap:
            raise ValueError(
                "Evidence cannot simultaneously support and "
                "contradict the same claim."
            )

        # A supported verdict requires supporting evidence.
        if self.verdict == "supported" and not supporting:
            raise ValueError(
                "A supported verdict requires supporting evidence."
            )

        # A contradicted verdict requires contradicting evidence.
        if self.verdict == "contradicted" and not contradicting:
            raise ValueError(
                "A contradicted verdict requires contradicting evidence."
            )

        # An insufficient verdict must not cite evidence as
        # either supporting or contradicting the claim.
        if self.verdict == "insufficient":
            if supporting or contradicting:
                raise ValueError(
                    "An insufficient verdict must not contain "
                    "supporting or contradicting evidence references."
                )

        return self


# ==================================================
# 6. INDIVIDUAL AGENT EXECUTION RESULT
# ==================================================

class AgentResult(BaseModel):

    agent_id: str

    model: str

    assigned_evidence_ids: list[str]

    response: AgentResponse | None = None

    is_correct: bool | None = None

    status: Literal["success", "failed"] = "success"

    error: str | None = None

    latency_seconds: float | None = None

    input_tokens: int | None = None

    output_tokens: int | None = None

    estimated_cost_usd: float | None = None


# ==================================================
# 7. COMPLETE EXPERIMENT RESULT
# ==================================================

class ExperimentResult(BaseModel):

    experiment_id: str

    task_id: str

    mode: str

    total_agents: int

    successful_agents: int

    failed_agents: int

    correct_agents: int

    accuracy: float

    results: list[AgentResult]

    total_input_tokens: int = 0

    total_output_tokens: int = 0

    total_estimated_cost_usd: float | None = None
