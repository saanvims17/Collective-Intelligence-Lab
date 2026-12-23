"""Budgeted local-Qwen τ-bench user simulator.

The benchmark's native UserSimulator owns the scenario prompt and state
transitions. This adapter replaces only the generation boundary.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from .budget import ResourceBudget
from .journal import ExecutionJournal
from .ollama import LocalQwenClient


def _get(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _user_history_to_ollama(messages: list[Any]) -> list[dict]:
    """Convert the role-flipped τ-bench user history to Ollama chat format."""
    converted: list[dict] = []
    for message in messages:
        role = _get(message, "role")
        content = _get(message, "content")
        if role in {"system", "user", "assistant"}:
            item: dict[str, Any] = {
                "role": role,
                "content": "" if content is None else str(content),
            }
            calls = _get(message, "tool_calls")
            if calls:
                if role != "assistant":
                    raise ValueError("Only user-simulator assistant history may contain tool calls.")
                item["tool_calls"] = []
                for call in calls:
                    arguments = _get(call, "arguments", {})
                    if not isinstance(arguments, dict):
                        raise ValueError("User tool-call arguments must be an object.")
                    item["tool_calls"].append({
                        "id": _get(call, "id", ""),
                        "type": "function",
                        "function": {
                            "name": _get(call, "name"),
                            "arguments": arguments,
                        },
                    })
            converted.append(item)
        elif role == "tool":
            if _get(message, "requestor") not in {None, "user"}:
                raise ValueError("User simulator history contains a tool result for the wrong requestor.")
            converted.append({
                "role": "tool",
                "tool_call_id": _get(message, "id", ""),
                "content": "" if content is None else str(content),
            })
        else:
            raise ValueError(f"Unsupported τ-bench user-history role: {role!r}")
    return converted


def build_local_qwen_tau2_user_class(
    client: LocalQwenClient,
    *,
    budget: ResourceBudget,
    journal: ExecutionJournal,
    max_user_turns: int,
):
    """Build a native τ-bench UserSimulator subclass backed only by local Qwen.

    The supplied budget must be the same task-level ResourceBudget used by the
    agent and any other model-backed participants. Its max_calls reservation
    must cover agent, aggregator, and the configured maximum user turns.
    max_user_turns is a hard per-task user-generation ceiling; no retries occur.
    """
    if type(max_user_turns) is not int or max_user_turns < 1:
        raise ValueError("max_user_turns must be a positive integer.")

    try:
        from tau2.data_model.message import ToolCall, UserMessage
        from tau2.user.user_simulator import UserSimulator
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package to use this adapter."
        ) from exc

    class LocalQwenTauBenchUser(UserSimulator):
        def __init__(
            self,
            instructions: str,
            tools: list[Any] | None = None,
            **kwargs: Any,
        ):
            # Keep τ-bench's native prompt construction, scenario handling,
            # state initialization, and half-duplex participant interface.
            super().__init__(
                llm=client.config["model"],
                instructions=instructions,
                tools=tools,
                llm_args={},
                **kwargs,
            )
            self._race_tool_schemas = (
                self._to_tool_schemas(tools) if tools else None
            )
            self._race_budget = budget
            self._race_journal = journal
            self._race_max_user_turns = max_user_turns
            self._race_user_turns = 0

        @staticmethod
        def _to_tool_schemas(tools: list[Any]) -> list[dict]:
            schemas = []
            for tool in tools:
                schema = _get(tool, "openai_schema")
                if callable(schema):
                    schema = schema()
                if not isinstance(schema, dict) or schema.get("type") != "function":
                    raise ValueError(
                        "Each τ-bench user tool must expose an OpenAI-compatible function schema."
                    )
                schemas.append(schema)
            return schemas

        def _generate_next_message(self, message: Any, state: Any):
            # Mirror τ-bench UserSimulator's state update exactly; the native
            # UserState.flip_roles() then constructs the user-perspective chat.
            from tau2.data_model.message import MultiToolMessage, ToolMessage

            if isinstance(message, MultiToolMessage):
                state.messages.extend(message.tool_messages)
            elif isinstance(message, ToolMessage):
                state.messages.append(message)
            elif message.has_content() or message.is_tool_call():
                state.messages.append(message)

            if self._race_user_turns >= self._race_max_user_turns:
                raise RuntimeError(
                    "τ-bench user-simulator turn ceiling reached; task must stop."
                )
            self._race_user_turns += 1

            history = _user_history_to_ollama(
                state.system_messages + state.flip_roles()
            )
            response = client.chat(
                history,
                tools=self._race_tool_schemas,
                budget=self._race_budget,
                journal=self._race_journal,
                call_label="tau_bench_user_turn",
            )
            raw_message = response.get("message", {})
            content = raw_message.get("content")
            if content is not None and not isinstance(content, str):
                raise ValueError("Ollama user-simulator content must be a string or null.")

            user_tool_calls = []
            for raw_call in raw_message.get("tool_calls") or []:
                function = raw_call.get("function")
                if not isinstance(function, dict) or not isinstance(function.get("name"), str):
                    raise ValueError("Ollama returned a malformed user tool call.")
                arguments = function.get("arguments", {})
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    raise ValueError("User tool-call arguments must decode to an object.")
                user_tool_calls.append(ToolCall(
                    id=raw_call.get("id") or uuid.uuid4().hex,
                    name=function["name"],
                    arguments=arguments,
                    requestor="user",
                ))

            user_message = UserMessage(
                role="user",
                content=content,
                tool_calls=user_tool_calls or None,
            )
            self._race_journal.append("tau_bench_user_turn_completed", {
                "call_label": "tau_bench_user_turn",
                "turn_index": self._race_user_turns,
                "prompt_eval_count": response.get("prompt_eval_count"),
                "eval_count": response.get("eval_count"),
                "tool_call_count": len(user_tool_calls),
                "stop_token_present": bool(
                    isinstance(content, str) and any(
                        token in content
                        for token in ("###STOP###", "###TRANSFER###", "###OUT-OF-SCOPE###")
                    )
                ),
            })
            return user_message

    return LocalQwenTauBenchUser
