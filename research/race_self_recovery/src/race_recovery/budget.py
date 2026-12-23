"""Per-task worst-case resource reservations for Qwen model calls.

Input-token counts are verified from Ollama responses after dispatch because this
client does not have a verified local tokenizer endpoint. The request-byte limit
is enforced before dispatch; output tokens are bounded by Ollama num_predict.
"""
from __future__ import annotations


class ResourceBudgetError(RuntimeError):
    pass


class ResourceBudget:
    def __init__(
        self,
        *,
        max_calls: int,
        input_tokens_per_call: int,
        output_tokens_per_call: int,
        max_total_input_tokens: int,
        max_total_output_tokens: int,
    ) -> None:
        values = (max_calls, input_tokens_per_call, output_tokens_per_call,
                  max_total_input_tokens, max_total_output_tokens)
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Resource budget values must be non-negative integers.")
        if max_calls < 1 or input_tokens_per_call < 1 or output_tokens_per_call < 1:
            raise ValueError("Call count and per-call token ceilings must be positive.")
        self.max_calls = max_calls
        self.input_tokens_per_call = input_tokens_per_call
        self.output_tokens_per_call = output_tokens_per_call
        self.max_total_input_tokens = max_total_input_tokens
        self.max_total_output_tokens = max_total_output_tokens
        self.reserved_input_tokens = max_calls * input_tokens_per_call
        self.reserved_output_tokens = max_calls * output_tokens_per_call
        if self.reserved_input_tokens > max_total_input_tokens:
            raise ResourceBudgetError(
                f"Worst-case input reservation {self.reserved_input_tokens} exceeds "
                f"task ceiling {max_total_input_tokens}."
            )
        if self.reserved_output_tokens > max_total_output_tokens:
            raise ResourceBudgetError(
                f"Worst-case output reservation {self.reserved_output_tokens} exceeds "
                f"task ceiling {max_total_output_tokens}."
            )
        self.dispatched_calls = 0
        self.actual_input_tokens = 0
        self.actual_output_tokens = 0

    def reserve_call(self) -> None:
        if self.dispatched_calls >= self.max_calls:
            raise ResourceBudgetError("Model-call reservation exhausted; dispatch blocked.")
        self.dispatched_calls += 1

    def record_response(self, input_tokens: int, output_tokens: int) -> None:
        if type(input_tokens) is not int or type(output_tokens) is not int:
            raise ResourceBudgetError("Usage counts must be integers.")
        if input_tokens < 0 or output_tokens < 0:
            raise ResourceBudgetError("Usage counts cannot be negative.")
        # Preserve observed usage even when it violates a ceiling. This method
        # raises only after updating counters so failed-run artifacts retain the
        # over-limit response usage rather than silently reporting zero.
        next_input = self.actual_input_tokens + input_tokens
        next_output = self.actual_output_tokens + output_tokens
        self.actual_input_tokens = next_input
        self.actual_output_tokens = next_output
        if input_tokens > self.input_tokens_per_call:
            raise ResourceBudgetError("Per-call input token ceiling exceeded after dispatch.")
        if output_tokens > self.output_tokens_per_call:
            raise ResourceBudgetError("Per-call output token ceiling exceeded after dispatch.")
        if next_input > self.max_total_input_tokens:
            raise ResourceBudgetError("Total task input token ceiling exceeded.")
        if next_output > self.max_total_output_tokens:
            raise ResourceBudgetError("Total task output token ceiling exceeded.")

    def snapshot(self) -> dict:
        return {
            "max_calls": self.max_calls,
            "dispatched_calls": self.dispatched_calls,
            "reserved_input_tokens": self.reserved_input_tokens,
            "reserved_output_tokens": self.reserved_output_tokens,
            "actual_input_tokens": self.actual_input_tokens,
            "actual_output_tokens": self.actual_output_tokens,
            "max_total_input_tokens": self.max_total_input_tokens,
            "max_total_output_tokens": self.max_total_output_tokens,
        }
