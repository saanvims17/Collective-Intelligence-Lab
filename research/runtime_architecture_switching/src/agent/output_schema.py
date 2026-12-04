"""Structured, observable output contract for one C1 reasoning step."""

from pydantic import BaseModel, ConfigDict, Field

from checkpoint.schema import CheckpointStatus, ExecutionState


class C1StepOutput(BaseModel):
    """Compact progress record; deliberately excludes private reasoning traces."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CheckpointStatus = Field(
        description="Whether the task is incomplete, complete, or uncertain."
    )
    completed_step: str = Field(
        description="One concise description of the work completed in this step."
    )
    provisional_answer: str = Field(
        description="Current best answer, or an empty string if not yet available."
    )
    supporting_evidence: list[str] = Field(
        description="Source IDs from the supplied evidence that support the answer."
    )
    uncertainties: list[str] = Field(
        description="Specific unresolved issues or conflicts."
    )
    remaining_tasks: list[str] = Field(
        description="Concrete work still required before a final answer."
    )
    assumptions: list[str] = Field(
        description="Explicit assumptions used so far."
    )

    def to_execution_state(self, previous: ExecutionState) -> ExecutionState:
        """Append this step's observable progress to the prior state."""
        return ExecutionState(
            status=self.status,
            completed_steps=previous.completed_steps + (self.completed_step,),
            provisional_answer=self.provisional_answer or None,
            supporting_evidence=tuple(self.supporting_evidence),
            uncertainties=tuple(self.uncertainties),
            remaining_tasks=tuple(self.remaining_tasks),
            assumptions=tuple(self.assumptions),
            observable_history=previous.observable_history
            + (f"C1 step {len(previous.completed_steps) + 1} completed.",),
        )
