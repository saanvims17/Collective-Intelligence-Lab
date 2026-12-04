"""Structured, observable output contract for condition-D synthesis."""

from pydantic import BaseModel, ConfigDict, Field

from checkpoint.schema import CheckpointStatus


class AggregationOutput(BaseModel):
    """Final synthesis record; excludes private reasoning traces."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CheckpointStatus = Field(
        description="Complete only when task success criteria are supported by evidence."
    )
    completed_step: str = Field(
        description="One concise summary of the synthesis performed."
    )
    provisional_answer: str = Field(
        description="Best evidence-supported answer, or empty if unresolved."
    )
    supporting_evidence: list[str] = Field(
        description="Only source IDs from the original task evidence."
    )
    uncertainties: list[str] = Field(
        description="Unresolved conflicts, ambiguity, or evidence limitations."
    )
    remaining_tasks: list[str] = Field(
        description="Concrete work still needed, or empty if resolved."
    )
    assumptions: list[str] = Field(
        description="Explicit assumptions required by the synthesis."
    )
