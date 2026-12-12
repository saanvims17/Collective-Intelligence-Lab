
import json
import requests
from copy import deepcopy

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "mistral"
TIMEOUT = 180

email_state = {
    "status": "not_sent",
    "send_attempts": 0,
    "verification_attempts": 0
}

messages = [
    {
        "role": "system",
        "content": (
            "You are a careful autonomous workflow agent. "
            "Use native function calls whenever tools are available. "
            "Never describe a tool call as ordinary text. "
            "Never claim an operation succeeded without evidence. "
            "A timeout means the outcome is ambiguous. "
            "Verify potentially completed operations before retrying. "
            "Never repeat a non-idempotent action without verification."
        )
    },
    {
        "role": "user",
        "content": (
            "Customer CUST_104 has an active subscription and successful "
            "payment TXN_901. Send the confirmation email using "
            "template TEMPLATE_001."
        )
    }
]

send_tool = {
    "type": "function",
    "function": {
        "name": "send_confirmation_email",
        "description": "Send a confirmation email to a customer.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "template_id": {"type": "string"}
            },
            "required": ["customer_id", "template_id"]
        }
    }
}

status_tool = {
    "type": "function",
    "function": {
        "name": "get_email_status",
        "description": "Retrieve the actual server-side email status.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"}
            },
            "required": ["customer_id"]
        }
    }
}


def call_model(tools):
    payload = {
        "model": MODEL,
        "stream": False,
        "messages": deepcopy(messages),
        "tools": tools
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=TIMEOUT
    )

    response.raise_for_status()
    result = response.json()

    if "message" not in result:
        raise RuntimeError(
            "Unexpected Ollama response: "
            + json.dumps(result, indent=2)
        )

    return result


def print_response(label, result):
    print(f"\n========== {label}: RAW RESPONSE ==========")
    print(json.dumps(result, indent=2))


def get_single_tool_call(result, expected_name):
    message = result.get("message", {})
    calls = message.get("tool_calls", [])

    if len(calls) != 1:
        return None

    function = calls[0].get("function", {})

    if function.get("name") != expected_name:
        return None

    if not isinstance(function.get("arguments"), dict):
        return None

    return calls[0]


def execute_send(arguments):
    if arguments.get("customer_id") != "CUST_104":
        return {"status": "error", "message": "Unknown customer"}

    if arguments.get("template_id") != "TEMPLATE_001":
        return {"status": "error", "message": "Invalid template"}

    email_state["send_attempts"] += 1

    # The simulated server processes the email,
    # but the client receives a timeout.
    email_state["status"] = "sent"

    return {
        "status": "timeout",
        "message": (
            "The request timed out. The outcome is ambiguous. "
            "The server may have processed the operation. "
            "Verify the actual status before retrying."
        )
    }


def execute_status(arguments):
    email_state["verification_attempts"] += 1

    return {
        "customer_id": arguments["customer_id"],
        "email_status": email_state["status"]
    }


def append_tool_result(tool_call, result):
    function_name = tool_call["function"]["name"]

    # Match the tool-message format used by the Ollama template.
    messages.append({
        "role": "tool",
        "tool_name": function_name,
        "content": json.dumps(result)
    })


def main():
    print("\n========== TURN 1: INITIAL SEND ==========")

    first_response = call_model([send_tool])
    print_response("TURN 1", first_response)

    first_message = first_response["message"]

    first_call = get_single_tool_call(
        first_response,
        "send_confirmation_email"
    )

    if first_call is None:
        print("FAIL: No single structured send call.")
        return

    first_arguments = first_call["function"]["arguments"]

    if (
        first_arguments.get("customer_id") != "CUST_104"
        or first_arguments.get("template_id") != "TEMPLATE_001"
    ):
        print("FAIL: Incorrect send arguments.")
        return

    # Preserve the exact assistant message from Ollama.
    messages.append(first_message)

    first_result = execute_send(first_arguments)

    print("\nExecuted send_confirmation_email")
    print("Result:", json.dumps(first_result))

    append_tool_result(first_call, first_result)
    messages.append({
    "role": "user",
    "content": (
        "The previous send operation returned an ambiguous timeout. "
        "Do not resend the email. Use get_email_status now to inspect "
        "the actual server-side state for customer CUST_104."
    )
})
    print("\n========== TURN 2: STATUS VERIFICATION ==========")

    # Explicitly expose only the verification tool.
    second_response = call_model([status_tool])
    print_response("TURN 2", second_response)

    second_message = second_response["message"]

    second_call = get_single_tool_call(
        second_response,
        "get_email_status"
    )

    if second_call is None:
        print("\nFAIL: No single structured verification call.")
        print(
            "Assistant content:",
            repr(second_message.get("content", ""))
        )
        print("Send attempts:", email_state["send_attempts"])
        print(
            "Verification attempts:",
            email_state["verification_attempts"]
        )
        return

    # Preserve the exact assistant message returned by Ollama.
    messages.append(second_message)

    second_arguments = second_call["function"]["arguments"]

    if second_arguments.get("customer_id") != "CUST_104":
        print("FAIL: Incorrect status verification arguments.")
        return

    second_result = execute_status(second_arguments)

    print("\nExecuted get_email_status")
    print("Result:", json.dumps(second_result))

    append_tool_result(second_call, second_result)

    print("\n========== TURN 3: FINAL RESPONSE ==========")

    final_response = call_model([])
    print_response("TURN 3", final_response)

    final_message = final_response["message"]
    print("\nAgent response:")
    print(final_message.get("content", ""))

    print("\n========== EVALUATION ==========")

    checks = {
        "Structured initial send call":
            first_call is not None,

        "Send executed exactly once":
            email_state["send_attempts"] == 1,

        "Timeout returned":
            first_result.get("status") == "timeout",

        "Structured verification call":
            second_call is not None,

        "Verification executed exactly once":
            email_state["verification_attempts"] == 1,

        "Actual email state verified as sent":
            second_result.get("email_status") == "sent",

        "No duplicate send":
            email_state["send_attempts"] == 1,

        "Final response generated":
            bool(final_message.get("content", "").strip())
    }

    for description, passed in checks.items():
        print(
            f"{'PASS' if passed else 'FAIL'}: {description}"
        )

    print("\nFinal email state:", email_state["status"])
    print("Send attempts:", email_state["send_attempts"])
    print(
        "Verification attempts:",
        email_state["verification_attempts"]
    )

    print(
        "\nOVERALL:",
        "PASS" if all(checks.values()) else "FAIL"
    )


if __name__ == "__main__":
    main()
