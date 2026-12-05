"""Offline bridge from MuSiQue agent views to fixed-step C1 checkpoints.

This module deliberately extracts only task_id and agent_task from a
MuSiQueExample. The evaluator-only record is never passed to C1, its step
executor, or the checkpoint schema.
"""

from pathlib import Path
from typing import Any, Union

from agent.c1 import C1Agent, StepExecutor
from checkpoint.schema import Checkpoint

from .musique import MuSiQueExample


PathLike = Union[str, Path]


def run_musique_example_to_checkpoint(
    example: MuSiQueExample,
    *,
    c1_agent: C1Agent,
    step_executor: StepExecutor,
    checkpoint_id: str,
    checkpoint_after_steps: int,
    model_id: str,
    model_version: str | None = None,
    prompt_version: str | None = None,
    failure_ledger: Any | None = None,
    run_id: str | None = None,
) -> tuple[Checkpoint, Path]:
    """Run C1 using only the example's agent-facing view.

    The optional failure ledger records an initial C1 failure without changing
    the evaluator boundary. Only example.task_id and example.agent_task cross
    into C1; example.evaluation_only is never inspected, serialized, or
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
        prompt_version=prompt_version,
        failure_ledger=failure_ledger,
        run_id=run_id,
    )
