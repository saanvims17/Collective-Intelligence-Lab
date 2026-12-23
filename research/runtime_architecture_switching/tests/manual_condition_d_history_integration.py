
"""Real local-Qwen Condition D integration test with non-empty history.

Run from the CIL repository root.

This is a manual integration test, not part of the offline pytest suite.
It makes four real local Ollama requests: three agents and one aggregator.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Resolve the runtime-switching source directory.
REPO_ROOT = Path(__file__).resolve().parents[3]
SRC = REPO_ROOT / "research" / "runtime_architecture_switching" / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent.ollama_aggregator import OllamaCentralAggregator
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OllamaC1StepExecutor
from budget.guard import ConditionTokenBudget
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


def main() -> None:
    print("=" * 72)
    print("CONDITION D — REAL QWEN INTEGRATION WITH NON-EMPTY HISTORY")
    print("=" * 72)

    # ---------------------------------------------------------
    # 1. Fixed model configuration
    # ---------------------------------------------------------

    config = OllamaConfig(
        model="qwen3.5:9b",
    )

    print(f"\nModel: {config.model}")
    print(f"Per-call input allowance: {config.max_input_tokens_per_call}")
    print(f"Per-call output allowance: {config.max_output_tokens}")
    print(f"Serialized request byte ceiling: {config.max_request_bytes_per_call}")
    print(f"Context window: {config.num_ctx}")

    # ---------------------------------------------------------
    # 2. Original task and evidence
    # ---------------------------------------------------------

    task = TaskData(
        question="Where was the technology conference held?",
        evidence=(
            Evidence(
                source_id="S1",
                content=(
                    "The technology conference was held in "
                    "Mysuru, Karnataka."
                ),
            ),
            Evidence(
                source_id="S2",
                content=(
                    "The conference venue was located in Mysuru."
                ),
            ),
        ),
        success_criteria=(
            "Identify the conference location using the supplied evidence.",
        ),
    )

    # ---------------------------------------------------------
    # 3. Non-empty checkpoint observable history
    # ---------------------------------------------------------

    initial_history = (
        "Checkpoint created from the original task.",
        "Evidence S1 was reviewed during initial execution.",
        "The location has not yet been finalized.",
    )

    initial_state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=(
            "Initial evidence review completed.",
        ),
        provisional_answer=None,
        supporting_evidence=("S1",),
        uncertainties=(
            "Additional verification may be useful.",
        ),
        remaining_tasks=(
            "Identify the conference location.",
        ),
        assumptions=(),
        observable_history=initial_history,
    )

    checkpoint = Checkpoint(
        checkpoint_id="condition_d_history_test",
        task_id="conference_location_test",
        task=task,
        execution_state=initial_state,
        metadata=CheckpointMetadata(
            model_id=config.model,
            model_version="qwen3.5:9b",
            prompt_version="ollama-c1-v1",
            input_tokens=0,
            output_tokens=0,
        ),
    )

    print("\nCheckpoint created.")
    print("Initial observable history:")
    for event in initial_state.observable_history:
        print(f"  - {event}")

    # ---------------------------------------------------------
    # 4. Shared Condition D budget
    #
    # Three agents + one aggregator.
    # No increase to existing per-call limits.
    # ---------------------------------------------------------

    d_budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=(
            config.max_input_tokens_per_call * 4
        ),
        output_token_limit=(
            config.max_output_tokens * 4
        ),
    )

    # ---------------------------------------------------------
    # 5. Create three isolated executors
    # ---------------------------------------------------------

    executors = []

    for stage in ("D1", "D2", "D3"):
        executor = OllamaC1StepExecutor(config=config)
        executor.condition_budget = d_budget
        executor.budget_stage = stage
        executors.append(executor)

    aggregator = OllamaCentralAggregator(config=config)
    aggregator.condition_budget = d_budget
    aggregator.budget_stage = "D_aggregator"

    # ---------------------------------------------------------
    # 6. Run three agents independently and in parallel
    # ---------------------------------------------------------

    print("\nStarting three parallel agents...")

    def run_agent(
        agent_number: int,
        executor: OllamaC1StepExecutor,
    ):
        result = executor(
            task,
            initial_state,
            step_number=2,
        )
        return agent_number, result

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(run_agent, i, executor)
            for i, executor in enumerate(executors, start=1)
        ]

        agent_results = [
            future.result()
            for future in futures
        ]

    agent_results.sort(key=lambda item: item[0])

    agent_states = tuple(
        result.state
        for _, result in agent_results
    )

    # ---------------------------------------------------------
    # 7. Print each agent's result and verify history
    # ---------------------------------------------------------

    print("\nAGENT RESULTS")

    for (agent_number, result), state in zip(
        agent_results,
        agent_states,
    ):
        print(f"\nD{agent_number}")
        print(f"Status: {state.status.value}")
        print(f"Answer: {state.provisional_answer}")
        print(f"Evidence: {state.supporting_evidence}")
        print(f"Input tokens: {result.input_tokens}")
        print(f"Output tokens: {result.output_tokens}")

        print("Observable history:")
        for event in state.observable_history:
            print(f"  - {event}")

        assert (
            state.observable_history[:len(initial_history)]
            == initial_history
        ), (
            f"D{agent_number} did not preserve the complete "
            "checkpoint history."
        )

    # ---------------------------------------------------------
    # 8. Run centralized aggregation
    # ---------------------------------------------------------

    print("\nStarting centralized aggregation...")

    aggregation_result = aggregator(
        checkpoint,
        agent_states,
    )

    final_state = aggregation_result.state

    print("\nAGGREGATOR RESULT")
    print(f"Status: {final_state.status.value}")
    print(f"Answer: {final_state.provisional_answer}")
    print(f"Evidence: {final_state.supporting_evidence}")
    print(f"Uncertainties: {final_state.uncertainties}")
    print(f"Remaining tasks: {final_state.remaining_tasks}")
    print(f"Input tokens: {aggregation_result.input_tokens}")
    print(f"Output tokens: {aggregation_result.output_tokens}")

    # ---------------------------------------------------------
    # 9. Verify final answer, evidence, and merged observable history
    # ---------------------------------------------------------

    assert final_state.status == CheckpointStatus.COMPLETE, (
        "Aggregator did not mark the evidence-supported task complete."
    )
    assert final_state.provisional_answer is not None
    assert "mysuru" in final_state.provisional_answer.casefold(), (
        "Aggregator answer did not identify Mysuru."
    )
    assert "S1" in final_state.supporting_evidence, (
        "Aggregator omitted the primary supporting evidence S1."
    )
    assert final_state.observable_history[:len(initial_history)] == initial_history

    for agent_number, state in enumerate(agent_states, start=1):
        added_events = state.observable_history[len(initial_history):]
        for event in added_events:
            assert f"D{agent_number} | {event}" in final_state.observable_history, (
                f"Final state dropped observable history from D{agent_number}."
            )

    # ---------------------------------------------------------
    # 10. Verify budget accounting
    # ---------------------------------------------------------

    snapshot = d_budget.snapshot()

    print("\nCONDITION D BUDGET SNAPSHOT")
    print(
        json.dumps(
            snapshot,
            indent=2,
            default=str,
        )
    )

    assert snapshot["completed_calls"] == 4, (
        "Expected exactly three agent calls and one aggregator call."
    )

    assert snapshot["pending_calls"] == 0, (
        "Unexpected pending token-budget reservations."
    )

    assert snapshot["halted"] is False, (
        "Condition D token budget was halted."
    )

    assert (
        snapshot["input_token_limit"]
        == config.max_input_tokens_per_call * 4
    )

    assert (
        snapshot["output_token_limit"]
        == config.max_output_tokens * 4
    )

    # ---------------------------------------------------------
    # 11. Final summary
    # ---------------------------------------------------------

    print("\n" + "=" * 72)
    print("CONDITION D INTEGRATION TEST: PASSED")
    print("=" * 72)

    print("Model:", config.model)
    print("Independent agents:", len(agent_states))
    print("Aggregator calls: 1")
    print("Total completed calls:", snapshot["completed_calls"])
    print("Pending calls:", snapshot["pending_calls"])
    print("Budget halted:", snapshot["halted"])
    print("Original checkpoint history: preserved")
    print("All three agent histories: retained with agent labels")
    print("Final answer:", final_state.provisional_answer)


if __name__ == "__main__":
    main()
