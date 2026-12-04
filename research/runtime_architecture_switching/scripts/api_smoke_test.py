"""One-request smoke test for the OpenAI-backed C1 executor.

Run from research/runtime_architecture_switching after setting OPENAI_API_KEY
and OPENAI_MODEL. Uses synthetic public-style evidence only.
"""

import os
from datetime import datetime, timezone

from agent.c1 import C1Agent
from agent.openai_executor import OpenAIC1StepExecutor
from budget import BudgetGuard, load_budget_policy
from checkpoint.schema import Evidence, TaskData


def main() -> None:
    model = os.getenv("OPENAI_MODEL")
    if not model:
        raise SystemExit("Set OPENAI_MODEL to an API model ID enabled for your project.")

    # Synthetic test data: do not replace with private or sensitive material.
    task = TaskData(
        question="Which planet is commonly known as the Red Planet?",
        evidence=(
            Evidence(
                source_id="S1",
                content=(
                    "Mars is commonly called the Red Planet because iron minerals "
                    "in its surface materials give it a reddish appearance."
                ),
            ),
        ),
        success_criteria=(
            "Identify Mars as the Red Planet.",
            "Support the answer using source S1.",
        ),
    )

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    policy = load_budget_policy("configs/budget.json")
    budget_guard = BudgetGuard(policy)
    executor = OpenAIC1StepExecutor(
        model=model,
        max_output_tokens=180,
        budget_guard=budget_guard,
        budget_stage="initial_c1",
    )
    agent = C1Agent(checkpoint_directory="data/checkpoints")

    checkpoint, path = agent.run_to_checkpoint(
        checkpoint_id=f"api_smoke_{run_id}",
        task_id=f"smoke_task_{run_id}",
        task=task,
        step_executor=executor,
        checkpoint_after_steps=1,  # exactly one API request
        model_id=model,
        model_version=model,
        prompt_version="c1-smoke-v1",
    )

    print("API smoke test completed.")
    print(f"Model: {model}")
    print(f"Checkpoint: {path}")
    print(f"Status: {checkpoint.execution_state.status.value}")
    print(f"Provisional answer: {checkpoint.execution_state.provisional_answer}")
    print(f"Supporting evidence: {checkpoint.execution_state.supporting_evidence}")
    print(f"Input tokens: {checkpoint.metadata.input_tokens}")
    print(f"Output tokens: {checkpoint.metadata.output_tokens}")
    print(f"Budget snapshot: {budget_guard.snapshot()}")


if __name__ == "__main__":
    main()
