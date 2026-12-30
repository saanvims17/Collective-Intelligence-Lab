
"""Opt-in exploratory Ollama adapters for the matched C/D comparison.

A and B remain diagnostic paths. C receives its own exploratory condition
budget. D1/D2/D3 and the D aggregator share one exploratory condition budget.
These adapters do not activate the legacy ConditionTokenBudget interface.
"""
from __future__ import annotations

import json
import re
from time import perf_counter_ns
from typing import Any

from checkpoint.schema import Checkpoint, CheckpointStatus, ExecutionState, TaskData

from .aggregation_schema import AggregationOutput
from .c1 import StepExecution
from .experiment_runner import AggregationResult, FourConditionRunner
from .ollama_aggregator import (
    OLLAMA_AGGREGATOR_INSTRUCTIONS,
    OLLAMA_AGGREGATION_SCHEMA,
    OllamaCentralAggregator,
    _agent_history_delta,
    _build_aggregation_payload,
)
from .ollama_budget import chat_with_condition_budget
from .ollama_client import OllamaChatClient
from .ollama_config import OllamaConfig
from .ollama_executor import (
    OLLAMA_C1_INSTRUCTIONS,
    OLLAMA_C1_JSON_SCHEMA,
)
from .ollama_exploratory_budget import (
    ExploratoryConditionBudget,
    ExploratoryBudgetPolicy,
)
from .ollama_exploratory_chat import chat_with_exploratory_budget
from .ollama_prompt_estimator import OllamaPromptEstimator
from .output_schema import C1StepOutput
from .request_metrics import RequestAttempt, RequestMetrics


class ExploratoryOllamaC1StepExecutor:
    """Stage-aware Ollama executor using exploratory budgets only for C/D."""

    def __init__(
        self,
        *,
        exploratory_budgets: dict[str, ExploratoryConditionBudget],
        prompt_estimator: OllamaPromptEstimator,
        config: OllamaConfig | None = None,
        client: Any | None = None,
        history_strategy: str = "cumulative",
    ) -> None:
        if not exploratory_budgets or not {"C", "D"}.issubset(exploratory_budgets):
            raise ValueError("Exploratory budgets for C and D are required.")
        if (
            exploratory_budgets["C"].condition != "C"
            or exploratory_budgets["D"].condition != "D"
        ):
            raise ValueError("Exploratory budget condition labels must be C and D.")

        self.config = config or OllamaConfig()
        self.client = client or OllamaChatClient(self.config)
        self.exploratory_budgets = exploratory_budgets
        self.prompt_estimator = prompt_estimator
        valid_history_strategies = {
            "cumulative", "stateless_c", "compacted_stateless_c", "bounded_stateless_c"
        }
        if history_strategy not in valid_history_strategies:
            raise ValueError(
                "history_strategy must be one of 'cumulative', 'stateless_c', "
                "'compacted_stateless_c', or 'bounded_stateless_c'."
            )
        self.history_strategy = history_strategy
        self._messages: list[dict[str, str]] = []
        self.request_attempts: list[RequestAttempt] = []
        self.budget_stage = "unassigned"
        self.condition_budget = None

        policy = exploratory_budgets["C"].policy
        if policy != exploratory_budgets["D"].policy:
            raise ValueError("C and D must use identical exploratory budget policies.")
        if policy.context_tokens != self.config.num_ctx:
            raise ValueError("Exploratory context policy must match Ollama num_ctx.")
        if policy.output_tokens_per_call != self.config.max_output_tokens:
            raise ValueError("Exploratory output cap must match Ollama num_predict.")

    @staticmethod
    def _bounded_state_payload(state: ExecutionState) -> dict:
        """Bound growing observable collections without mutating checkpoint state."""
        payload = state.model_dump(mode="json")
        payload["completed_steps"] = payload["completed_steps"][-2:]
        payload["assumptions"] = payload["assumptions"][-2:]

        # Retain the most recent occurrence of each event, then the latest two.
        seen: set[str] = set()
        latest_unique_reversed: list[str] = []
        for event in reversed(payload["observable_history"]):
            if event not in seen:
                seen.add(event)
                latest_unique_reversed.append(event)
        payload["observable_history"] = list(reversed(latest_unique_reversed[:2]))
        return payload

    @staticmethod
    def _compacted_state_payload(state: ExecutionState) -> dict:
        """Compact consecutive generated C1 completion events without dropping state."""
        payload = state.model_dump(mode="json")
        events = payload["observable_history"]
        compacted: list[str] = []
        index = 0

        while index < len(events):
            match = re.fullmatch(r"C1 step (\d+) completed\.", events[index])
            if match is None:
                compacted.append(events[index])
                index += 1
                continue

            start = int(match.group(1))
            end = start
            next_index = index + 1

            while next_index < len(events):
                next_match = re.fullmatch(
                    r"C1 step (\d+) completed\.", events[next_index]
                )
                if next_match is None or int(next_match.group(1)) != end + 1:
                    break
                end += 1
                next_index += 1

            if end > start:
                compacted.append(f"C1 steps {start}-{end} completed.")
            else:
                compacted.append(events[index])

            index = next_index

        payload["observable_history"] = compacted
        return payload

    @property
    def model(self) -> str:
        return self.config.model

    @property
    def model_digest(self) -> str:
        return self.config.expected_model_digest

    @property
    def max_input_tokens_per_call(self) -> int:
        return self.config.max_input_tokens_per_call

    @property
    def max_request_bytes_per_call(self) -> int:
        return self.config.max_request_bytes_per_call

    @property
    def max_output_tokens(self) -> int:
        return self.config.max_output_tokens

    @property
    def supports_condition_token_budget(self) -> bool:
        # Prevent FourConditionRunner from creating its legacy 12,288-token pools.
        return False

    @property
    def conversation_length(self) -> int:
        return len(self._messages)

    def _request(self, messages: list[dict[str, str]]) -> dict:
        if self.budget_stage == "C":
            budget = self.exploratory_budgets["C"]
        elif self.budget_stage in {"D1", "D2", "D3"}:
            budget = self.exploratory_budgets["D"]
        else:
            # B is a diagnostic baseline, outside the matched C/D pools.
            budget = None

        if budget is not None:
            return chat_with_exploratory_budget(
                self.client,
                messages=messages,
                output_schema=OLLAMA_C1_JSON_SCHEMA,
                condition_budget=budget,
                prompt_estimator=self.prompt_estimator,
                request_attempts=self.request_attempts,
            )

        return chat_with_condition_budget(
            self.client,
            messages=messages,
            output_schema=OLLAMA_C1_JSON_SCHEMA,
            condition_budget=None,
            max_input_tokens=self.max_input_tokens_per_call,
            max_output_tokens=self.max_output_tokens,
            max_request_bytes=self.max_request_bytes_per_call,
            request_attempts=self.request_attempts,
        )

    def __call__(
        self,
        task: TaskData,
        previous_state: ExecutionState,
        step_number: int,
    ) -> StepExecution:
        if step_number < 1:
            raise ValueError("step_number must be at least 1.")

        stateless_c = (
            self.history_strategy in {
                "stateless_c", "compacted_stateless_c", "bounded_stateless_c"
            }
            and self.budget_stage == "C"
        )
        bounded_stateless_c = (
            self.history_strategy == "bounded_stateless_c"
            and self.budget_stage == "C"
        )
        if bounded_stateless_c:
            state_payload = self._bounded_state_payload(previous_state)
        elif self.history_strategy == "compacted_stateless_c" and self.budget_stage == "C":
            state_payload = self._compacted_state_payload(previous_state)
        else:
            state_payload = previous_state.model_dump(mode="json")

        if not self._messages or stateless_c:
            messages = [
                {"role": "system", "content": OLLAMA_C1_INSTRUCTIONS},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "step_number": step_number,
                            "task": task.model_dump(mode="json"),
                            "previous_observable_state": state_payload,
                            "instruction": "Perform the next useful task step.",
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                },
            ]
        else:
            messages = list(self._messages) + [
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "step_number": step_number,
                            "previous_observable_state": state_payload,
                            "instruction": (
                                "Continue the same task and perform the next useful step."
                            ),
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                }
            ]

        attempt_offset = len(self.request_attempts)
        started = perf_counter_ns()
        response = self._request(messages)
        latency_ms = (perf_counter_ns() - started) / 1_000_000

        # Capture the phase-specific attempt timings separately from the
        # outer call duration. The generation attempt is the HTTP wall time.
        attempts = self.request_attempts[attempt_offset:]

        preflight_ms = next(
            (
                item.latency_ms
                for item in attempts
                if item.phase == "preflight" and item.status == "succeeded"
            ),
            0.0,
        )

        generation_http_ms = next(
            (
                item.latency_ms
                for item in attempts
                if item.phase == "generation" and item.status == "succeeded"
            ),
            latency_ms,
        )

        if response.get("done") is not True or response.get("done_reason") != "stop":
            raise RuntimeError("Ollama response did not complete successfully.")

        message = response.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise RuntimeError("Ollama response is missing assistant message content.")

        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama response contains empty structured output.")

        try:
            parsed = C1StepOutput.model_validate(json.loads(content))
        except Exception as exc:
            raise ValueError(
                f"Ollama output violates the C1 output contract: {exc}"
            ) from exc

        if not parsed.completed_step.strip():
            raise ValueError("A C1 step must include a non-empty completed-step description.")

        evidence_ids = {item.source_id for item in task.evidence}
        invalid_ids = set(parsed.supporting_evidence) - evidence_ids
        if invalid_ids:
            raise ValueError(
                "C1 cited unknown evidence IDs: " + ", ".join(sorted(invalid_ids))
            )

        if (
            parsed.status == CheckpointStatus.COMPLETE
            and not parsed.provisional_answer.strip()
        ):
            raise ValueError("A complete C1 step must include a provisional answer.")

        prompt_tokens = response.get("prompt_eval_count")
        output_tokens = response.get("eval_count")

        if (
            type(prompt_tokens) is not int
            or prompt_tokens < 0
            or type(output_tokens) is not int
            or output_tokens < 0
        ):
            raise RuntimeError("Ollama response is missing valid token counts.")

        eval_ns = response.get("eval_duration")
        generation_ms = (
            eval_ns / 1_000_000
            if type(eval_ns) is int and eval_ns >= 0
            else generation_http_ms
        )

        if not stateless_c:
            self._messages = messages + [
                {"role": "assistant", "content": content}
            ]

        metrics = RequestMetrics(
            preflight_latency_ms=preflight_ms,
            generation_latency_ms=generation_ms,
            generation_http_latency_ms=generation_http_ms,
            # The diagnostic B path uses the legacy byte-size preflight,
            # which intentionally does not claim a token estimate. In that
            # case, retain the provider-observed prompt count as the only
            # defensible token-valued metric.
            counted_input_tokens=next(
                (
                    item.counted_input_tokens
                    for item in attempts
                    if (
                        item.phase == "preflight"
                        and item.status == "succeeded"
                        and item.counted_input_tokens is not None
                    )
                ),
                prompt_tokens,
            ),
            generation_input_tokens=prompt_tokens,
            output_tokens=output_tokens,
        )

        return StepExecution(
            state=parsed.to_execution_state(previous_state),
            input_tokens=prompt_tokens,
            output_tokens=output_tokens,
            request_metrics=metrics,
        )


class ExploratoryOllamaCentralAggregator(OllamaCentralAggregator):
    """Condition-D aggregator using the same exploratory budget as D1-D3."""

    def __init__(
        self,
        *,
        exploratory_budgets: dict[str, ExploratoryConditionBudget],
        prompt_estimator: OllamaPromptEstimator,
        config: OllamaConfig | None = None,
        client: Any | None = None,
    ) -> None:
        super().__init__(config=config, client=client)

        if "D" not in exploratory_budgets:
            raise ValueError("Shared exploratory D budget is required.")

        self.exploratory_budgets = exploratory_budgets
        self.prompt_estimator = prompt_estimator

        policy = exploratory_budgets["D"].policy
        if policy.context_tokens != self.config.num_ctx:
            raise ValueError("Exploratory context policy must match Ollama num_ctx.")
        if policy.output_tokens_per_call != self.config.max_output_tokens:
            raise ValueError("Exploratory output cap must match Ollama num_predict.")

    @property
    def supports_condition_token_budget(self) -> bool:
        return False

    def __call__(
        self,
        checkpoint: Checkpoint,
        agent_states: tuple[ExecutionState, ...],
    ) -> AggregationResult:
        if len(agent_states) != 3:
            raise ValueError("Condition-D aggregation requires exactly three agents.")

        evidence_ids = sorted(
            {item.source_id for item in checkpoint.task.evidence}
        )
        payload = _build_aggregation_payload(checkpoint, agent_states)

        aggregation_schema = json.loads(
            json.dumps(OLLAMA_AGGREGATION_SCHEMA)
        )
        aggregation_schema["properties"]["supporting_evidence"]["items"] = {
            "type": "string",
            "enum": evidence_ids,
        }

        messages = [
            {"role": "system", "content": OLLAMA_AGGREGATOR_INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps(
                    payload,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ]

        attempt_offset = len(self.request_attempts)
        started = perf_counter_ns()

        response = chat_with_exploratory_budget(
            self.client,
            messages=messages,
            output_schema=aggregation_schema,
            condition_budget=self.exploratory_budgets["D"],
            prompt_estimator=self.prompt_estimator,
            request_attempts=self.request_attempts,
        )

        latency_ms = (perf_counter_ns() - started) / 1_000_000

        attempts = self.request_attempts[attempt_offset:]

        preflight_ms = next(
            (
                item.latency_ms
                for item in attempts
                if item.phase == "preflight" and item.status == "succeeded"
            ),
            0.0,
        )

        generation_http_ms = next(
            (
                item.latency_ms
                for item in attempts
                if item.phase == "generation" and item.status == "succeeded"
            ),
            latency_ms,
        )

        if response.get("done") is not True or response.get("done_reason") != "stop":
            raise RuntimeError("Ollama aggregator response did not complete successfully.")

        message = response.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise RuntimeError("Ollama aggregator is missing assistant message content.")

        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama aggregator returned empty structured output.")

        try:
            parsed = AggregationOutput.model_validate_json(content)
        except Exception as exc:
            raise ValueError(
                f"Ollama aggregator output violates schema: {exc}"
            ) from exc

        if not parsed.completed_step.strip():
            raise ValueError("Aggregator completed-step description must be non-empty.")

        invalid_ids = set(parsed.supporting_evidence) - set(evidence_ids)
        if invalid_ids:
            raise ValueError(
                "Aggregator cited unknown evidence IDs: "
                + ", ".join(sorted(invalid_ids))
            )

        if len(parsed.supporting_evidence) != len(set(parsed.supporting_evidence)):
            raise ValueError("Aggregator returned duplicate evidence IDs.")

        answer = parsed.provisional_answer.strip()
        if parsed.status == CheckpointStatus.COMPLETE and not answer:
            raise ValueError("A complete aggregation must include a provisional answer.")

        prompt_tokens = response.get("prompt_eval_count")
        output_tokens = response.get("eval_count")

        if (
            type(prompt_tokens) is not int
            or prompt_tokens < 0
            or type(output_tokens) is not int
            or output_tokens < 0
        ):
            raise RuntimeError(
                "Ollama aggregator response is missing valid token counts."
            )

        state = ExecutionState(
            status=parsed.status,
            completed_steps=(
                checkpoint.execution_state.completed_steps
                + (parsed.completed_step,)
            ),
            provisional_answer=answer or None,
            supporting_evidence=tuple(parsed.supporting_evidence),
            uncertainties=tuple(parsed.uncertainties),
            remaining_tasks=tuple(parsed.remaining_tasks),
            assumptions=tuple(parsed.assumptions),
            observable_history=(
                checkpoint.execution_state.observable_history
                + tuple(
                    f"D{index} | {event}"
                    for index, agent_state in enumerate(agent_states, start=1)
                    for event in _agent_history_delta(
                        checkpoint.execution_state.observable_history,
                        agent_state.observable_history,
                    )
                )
                + ("D_AGGREGATOR | Condition-D centralized synthesis completed.",)
            ),
        )

        eval_ns = response.get("eval_duration")
        generation_ms = (
            eval_ns / 1_000_000
            if type(eval_ns) is int and eval_ns >= 0
            else generation_http_ms
        )

        metrics = RequestMetrics(
            preflight_latency_ms=preflight_ms,
            generation_latency_ms=generation_ms,
            generation_http_latency_ms=generation_http_ms,
            counted_input_tokens=next(
                (
                    item.counted_input_tokens
                    for item in attempts
                    if (
                        item.phase == "preflight"
                        and item.status == "succeeded"
                        and item.counted_input_tokens is not None
                    )
                ),
                prompt_tokens,
            ),
            generation_input_tokens=prompt_tokens,
            output_tokens=output_tokens,
        )

        return AggregationResult(
            state=state,
            input_tokens=prompt_tokens,
            output_tokens=output_tokens,
            elapsed_ms=latency_ms,
            request_metrics=metrics,
        )


class ExploratoryFourConditionRunner(FourConditionRunner):
    """Four-condition runner that validates the exploratory C/D call plan."""
    # Exploratory budgets are governed by their own policy, not the frozen
    # technical-pilot approval record enforced by the base runner.
    requires_local_qwen_protocol_approval = False

    def __init__(
        self,
        *,
        executor_factory: Any,
        aggregator: ExploratoryOllamaCentralAggregator,
        exploratory_budgets: dict[str, ExploratoryConditionBudget],
        post_checkpoint_steps: int = 1,
    ) -> None:
        if not {"C", "D"}.issubset(exploratory_budgets):
            raise ValueError("Exploratory budgets for C and D are required.")

        expected_calls = 3 * post_checkpoint_steps + 1
        policies = {
            exploratory_budgets["C"].policy,
            exploratory_budgets["D"].policy,
        }

        if len(policies) != 1:
            raise ValueError("C and D must use identical exploratory budget policies.")

        policy = exploratory_budgets["C"].policy
        if policy.call_opportunities != expected_calls:
            raise ValueError(
                "Exploratory call_opportunities must equal 3 * "
                "post_checkpoint_steps + 1; expected "
                f"{expected_calls}, received {policy.call_opportunities}."
            )

        if aggregator.exploratory_budgets is not exploratory_budgets:
            raise ValueError(
                "Aggregator must share the runner's exact exploratory budget mapping."
            )

        self.exploratory_budgets = exploratory_budgets

        super().__init__(
            executor_factory=executor_factory,
            aggregator=aggregator,
            post_checkpoint_steps=post_checkpoint_steps,
        )

    def _create_executor(self, stage: str):
        executor = super()._create_executor(stage)

        if (
            getattr(executor, "exploratory_budgets", None)
            is not self.exploratory_budgets
        ):
            raise ValueError(
                f"Executor for {stage} must share the runner's exact exploratory budget mapping."
            )

        return executor


def build_exploratory_budgets(
    policy: ExploratoryBudgetPolicy | None = None,
) -> dict[str, ExploratoryConditionBudget]:
    """Create the two independent, matched C and D exploratory pools."""

    resolved = policy or ExploratoryBudgetPolicy()

    return {
        "C": ExploratoryConditionBudget(condition="C", policy=resolved),
        "D": ExploratoryConditionBudget(condition="D", policy=resolved),
    }
