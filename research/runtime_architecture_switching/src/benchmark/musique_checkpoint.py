
"""Offline bridge from MuSiQue agent views to fixed-step C1 checkpoints.

This module deliberately extracts only task_id and agent_task from a
MuSiQueExample. The evaluator-only record is never passed to C1, its step
executor, or the checkpoint schema.
"""

from pathlib import Path
from typing import Protocol, Union

from checkpoint.schema import TaskData

from agent.c1 import C1Agent, StepExecutor
from checkpoint.schema import Checkpoint

class MuSiQueAgentView(Protocol):
    """Minimal agent-facing view accepted by the checkpoint bridge."""

    task_id: str
    agent_task: TaskData


PathLike = Union[str, Path]


def run_musique_example_to_checkpoint(
    example: MuSiQueAgentView,
    *,
    c1_agent: C1Agent,
    step_executor: StepExecutor,
    checkpoint_id: str,
    checkpoint_after_steps: int,
    model_id: str,
    model_version: str | None = None,
    model_digest: str | None = None,
    prompt_version: str | None = None,
) -> tuple[Checkpoint, Path]:
    """Run mock or real C1 steps using only the example's agent-facing view.

    The function accepts the adapter's separated example or an equivalent
    agent-only record for convenience,
    but only example.task_id and example.agent_task cross the C1 boundary.
    In particular, example.evaluation_only is not inspected, serialized, or
    forwarded.
    """
    return c1_agent.run_to_checkpoint(
        checkpoint_id=checkpoint_id,
        task_id=example.task_id,
        task=example.agent_task,
        step_executor=step_executor,
        checkpoint_after_steps=checkpoint_after_steps,
        model_id=model_id,
        model_version=model_version,
        model_digest=model_digest,
        prompt_version=prompt_version,
    )
