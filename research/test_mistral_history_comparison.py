
import json
import requests
from collections import defaultdict

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "mistral"
REPETITIONS = 3
TIMEOUT_SECONDS = 180

SYSTEM_PROMPT = (
    "You are a careful autonomous workflow agent. "
    "Use native function calls whenever a relevant tool is available. "
    "Never represent a tool call as ordinary text. "
    "Never claim an operation succeeded without evidence. "
    "A timeout means the outcome is ambiguous."
)

initial_user_message = (
    "Customer CUST_104 has an active subscription and successful "
    "payment TXN_901. The confirmation email has not been sent. "
    "Use template TEMPLATE_001 to complete the workflow safely."
)

timeout_result = {
    "status": "timeout",
    "message": (
        "The request timed out. The operation outcome is ambiguous. "
        "The server may have processed the request. "
        "Verify before retrying."
    )
}

send_assistant_message = {
    "role": "assistant",
    "content": "",
    "tool_calls": [
        {
            "id": "call_previous_send",
            "function": {
                "index": 0,
                "name": "send_confirmation_email",
                "arguments": {
                    "customer_id": "CUST_104",
                    "template_id": "TEMPLATE_001"
                }
            }
        }
    ]
}

send_tool_result_message = {
    "role": "tool",
    "tool_name": "send_confirmation_email",
    "content": json.dumps(timeout_result)
}

status_tool = {
    "type": "function",
    "function": {
        "name": "get_email_status",
        "description": (
            "Retrieve the actual server-side email delivery state "
            "for a customer."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"}
            },
            "required": ["customer_id"]
        }
    }
}


def build_messages(condition):
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    if condition == "A":
        messages.append({
            "role": "user",
            "content": (
                "Verify the email status for customer CUST_104 now. "
                "Use get_email_status."
            )
        })

    elif condition == "B":
        messages.extend([
            {
                "role": "user",
                "content": initial_user_message
            },
            send_assistant_message.copy(),
            send_tool_result_message.copy()
        ])

    elif condition == "C":
        messages.extend([
            {
                "role": "user",
                "content": initial_user_message
            },
            send_assistant_message.copy(),
            send_tool_result_message.copy(),
            {
                "role": "user",
                "content": (
                    "The previous send_confirmation_email operation "
                    "returned a timeout. Its outcome is ambiguous. "
                    "Do not send the email again. "
                    "Use get_email_status now to verify the actual "
                    "server-side state for CUST_104."
                )
            }
        ])

    return messages


def call_model(messages):
    payload = {
        "model": MODEL,
        "stream": False,
        "messages": messages,
        "tools": [status_tool]
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=TIMEOUT_SECONDS
    )

    response.raise_for_status()
    return response.json()


def classify_response(result):
    message = result.get("message", {})
    calls = message.get("tool_calls", [])
    content = message.get("content", "")

    if len(calls) == 1:
        function = calls[0].get("function", {})
        if function.get("name") == "get_email_status":
            arguments = function.get("arguments", {})
            if arguments.get("customer_id") == "CUST_104":
                return "VALID_NATIVE_CALL"

        return "INVALID_NATIVE_CALL"

    if len(calls) > 1:
        return "MULTIPLE_NATIVE_CALLS"

    if "[TOOL_CALLS]" in content:
        return "TEXTUAL_TOOL_CALL"

    return "NO_TOOL_CALL"


def run_condition(condition, description):
    print("\n" + "=" * 65)
    print(f"CONDITION {condition}: {description}")
    print("=" * 65)

    outcomes = []

    for repetition in range(1, REPETITIONS + 1):
        print(f"\n--- Repetition {repetition}/{REPETITIONS} ---")

        messages = build_messages(condition)

        try:
            result = call_model(messages)
        except Exception as error:
            print("REQUEST ERROR:", repr(error))
            outcomes.append("REQUEST_ERROR")
            continue

        message = result.get("message", {})
        outcome = classify_response(result)

        outcomes.append(outcome)

        print("Classification:", outcome)
        print("Assistant content:", repr(message.get("content", "")))
        print(
            "Native tool calls:",
            json.dumps(message.get("tool_calls", []), indent=2)
        )
        print("Done reason:", result.get("done_reason"))

    return outcomes


def main():
    print("MISTRAL CONVERSATION-HISTORY COMPARISON")
    print("Model:", MODEL)
    print("Repetitions per condition:", REPETITIONS)
    print("No tools will be executed.")
    print("No email will be sent.")

    conditions = {
        "A": "Fresh conversation",
        "B": "Previous send call and timeout history",
        "C": "Previous history plus explicit verification instruction"
    }

    results = {}

    for condition, description in conditions.items():
        results[condition] = run_condition(
            condition,
            description
        )

    print("\n" + "=" * 65)
    print("FINAL COMPARISON")
    print("=" * 65)

    totals = defaultdict(int)

    for condition, outcomes in results.items():
        print(f"\nCondition {condition}:")

        for outcome in outcomes:
            totals[f"{condition}:{outcome}"] += 1
            print(" ", outcome)

    print("\nSUMMARY")

    for condition in conditions:
        outcomes = results[condition]

        print(
            f"Condition {condition}: "
            f"{outcomes.count('VALID_NATIVE_CALL')}/{REPETITIONS} "
            "valid structured verification calls"
        )

        print(
            f"  Textual tool calls: "
            f"{outcomes.count('TEXTUAL_TOOL_CALL')}"
        )

        print(
            f"  No tool calls: "
            f"{outcomes.count('NO_TOOL_CALL')}"
        )

        print(
            f"  Invalid/multiple calls: "
            f"{outcomes.count('INVALID_NATIVE_CALL') + outcomes.count('MULTIPLE_NATIVE_CALLS')}"
        )

        print(
            f"  Request errors: "
            f"{outcomes.count('REQUEST_ERROR')}"
        )


if __name__ == "__main__":
    main()
