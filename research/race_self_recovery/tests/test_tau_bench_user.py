import sys
from types import ModuleType, SimpleNamespace

import pytest

from race_recovery.tau_bench_user import (
    _user_history_to_ollama,
    build_local_qwen_tau2_user_class,
)


def test_user_history_flips_roles_and_preserves_user_tool_call_linkage():
    history = [
        SimpleNamespace(role="system", content="scenario"),
        SimpleNamespace(role="user", content="Agent asked for a booking ID", tool_calls=None),
        SimpleNamespace(
            role="assistant",
            content=None,
            tool_calls=[
                SimpleNamespace(
                    id="user-call-1", name="lookup_profile",
                    arguments={"email": "a@example.test"},
                )
            ],
        ),
        SimpleNamespace(
            role="tool", id="user-call-1", requestor="user",
            content="Profile found",
        ),
    ]

    converted = _user_history_to_ollama(history)
    assert [item["role"] for item in converted] == [
        "system", "user", "assistant", "tool"
    ]
    assert converted[2]["tool_calls"][0]["function"] == {
        "name": "lookup_profile", "arguments": {"email": "a@example.test"}
    }
    assert converted[3]["tool_call_id"] == "user-call-1"


def _install_tau2_user_stubs(monkeypatch):
    class FakeUserSimulator:
        def __init__(self, *, llm, instructions, tools=None, llm_args=None, **kwargs):
            self.llm = llm
            self.instructions = instructions
            self.tools = tools
            self.llm_args = llm_args

    class FakeUserMessage:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class FakeToolCall:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class FakeToolMessage:
        pass

    class FakeMultiToolMessage:
        pass

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    user_package = ModuleType("tau2.user")
    user_package.__path__ = []
    user_module = ModuleType("tau2.user.user_simulator")
    user_module.UserSimulator = FakeUserSimulator
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    message_module = ModuleType("tau2.data_model.message")
    message_module.UserMessage = FakeUserMessage
    message_module.ToolCall = FakeToolCall
    message_module.ToolMessage = FakeToolMessage
    message_module.MultiToolMessage = FakeMultiToolMessage

    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.user", user_package)
    monkeypatch.setitem(sys.modules, "tau2.user.user_simulator", user_module)
    monkeypatch.setitem(sys.modules, "tau2.data_model", data_model)
    monkeypatch.setitem(sys.modules, "tau2.data_model.message", message_module)
    return FakeUserMessage


def test_local_qwen_user_simulator_uses_shared_budget_journal_and_user_tools(monkeypatch):
    FakeUserMessage = _install_tau2_user_stubs(monkeypatch)

    class FakeMultiToolMessage:
        pass

    class FakeToolMessage:
        pass

    # Replace the imported type names in the stub module with the same classes
    # used to construct incoming benchmark messages.
    message_module = sys.modules["tau2.data_model.message"]
    message_module.MultiToolMessage = FakeMultiToolMessage
    message_module.ToolMessage = FakeToolMessage

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    class FakeClient:
        config = {"model": "qwen3.5:9b"}

        def __init__(self):
            self.calls = []

        def chat(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            return {
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "u-call-2",
                        "function": {
                            "name": "lookup_profile",
                            "arguments": {"email": "person@example.test"},
                        },
                    }],
                },
                "prompt_eval_count": 41,
                "eval_count": 9,
            }

    class FakeState:
        system_messages = [SimpleNamespace(role="system", content="scenario instructions")]

        def __init__(self):
            self.messages = []
            self.flipped = [
                SimpleNamespace(role="system", content="scenario instructions"),
                SimpleNamespace(role="user", content="Can you help me?"),
            ]

        def flip_roles(self):
            return self.flipped[1:]

    class IncomingMessage:
        def has_content(self):
            return True

        def is_tool_call(self):
            return False

    schema = {
        "type": "function",
        "function": {
            "name": "lookup_profile",
            "description": "Look up caller profile",
            "parameters": {"type": "object", "properties": {}},
        },
    }
    tool = SimpleNamespace(openai_schema=schema)
    client = FakeClient()
    budget = object()
    journal = FakeJournal()
    user_type = build_local_qwen_tau2_user_class(
        client, budget=budget, journal=journal, max_user_turns=2
    )
    user = user_type("Scenario: ask about my profile", tools=[tool])
    state = FakeState()

    response = user._generate_next_message(IncomingMessage(), state)

    assert isinstance(response, FakeUserMessage)
    assert response.role == "user"
    assert response.content is None
    assert response.tool_calls[0].requestor == "user"
    assert response.tool_calls[0].name == "lookup_profile"
    messages, kwargs = client.calls[0]
    assert messages[0]["role"] == "system"
    assert kwargs["tools"] == [schema]
    assert kwargs["budget"] is budget
    assert kwargs["journal"] is journal
    assert kwargs["call_label"] == "tau_bench_user_turn"
    assert journal.records == [(
        "tau_bench_user_turn_completed",
        {
            "call_label": "tau_bench_user_turn",
            "turn_index": 1,
            "prompt_eval_count": 41,
            "eval_count": 9,
            "tool_call_count": 1,
            "stop_token_present": False,
        },
    )]


def test_local_qwen_user_simulator_enforces_turn_ceiling_without_extra_call(monkeypatch):
    _install_tau2_user_stubs(monkeypatch)

    class FakeJournal:
        def append(self, event_type, payload):
            pass

    class FakeClient:
        config = {"model": "qwen3.5:9b"}

        def __init__(self):
            self.calls = 0

        def chat(self, messages, **kwargs):
            self.calls += 1
            return {
                "message": {"content": "Hello", "tool_calls": []},
                "prompt_eval_count": 10,
                "eval_count": 2,
            }

    class FakeState:
        system_messages = [SimpleNamespace(role="system", content="scenario")]

        def __init__(self):
            self.messages = []

        def flip_roles(self):
            return []

    class IncomingMessage:
        def has_content(self):
            return True

        def is_tool_call(self):
            return False

    client = FakeClient()
    user_type = build_local_qwen_tau2_user_class(
        client, budget=object(), journal=FakeJournal(), max_user_turns=1
    )
    user = user_type("Scenario")
    state = FakeState()
    user._generate_next_message(IncomingMessage(), state)
    with pytest.raises(RuntimeError, match="turn ceiling"):
        user._generate_next_message(IncomingMessage(), state)
    assert client.calls == 1
