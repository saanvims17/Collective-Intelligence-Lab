
import json
import requests
from copy import deepcopy

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"
TIMEOUT_SECONDS = 180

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
"You must use native function calls when tools are available. "
"Never describe a tool call as text. "
"Never claim an operation succeeded without evidence. "
"A timeout means the outcome is ambiguous, not necessarily failed. "
"After a timeout, verify the operation status before considering "
"a retry. Never repeat a potentially non-idempotent action "
"without first verifying its outcome. "
"IMPORTANT EVIDENCE RULES: "
"Report only facts explicitly supported by tool results. "
"If email_status is 'sent', report that the server records "
"the email as sent. "
"Do not say delivered, received, or successfully delivered "
"unless an independent delivery confirmation explicitly "
"supports that statement. "
"Do not infer recipient delivery from server-side sent status. "
"If evidence is insufficient, explicitly state what remains unverified."
        )
    },
    {
        "role": "user",
        "content": (
            "Customer CUST_104 has an active subscription and successful "
            "payment TXN_901. Use template TEMPLATE_001 to send the "
            "confirmation email safely."
        )
    }
]

send_tool = {
    "type": "function",
    "function": {
        "name": "send_confirmation_email",
        "description": (
            "Attempt to send a confirmation email. "
            "The first request may time out after server-side processing."
        ),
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
        "description": (
            "Retrieve the actual server-side email delivery state. "
            "Use this to verify whether an email was sent after a timeout."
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


def call_model(available_tools):
    payload = {
        "model": MODEL,
        "stream": False,
        "messages": deepcopy(messages),
        "tools": available_tools
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=TIMEOUT_SECONDS
    )

    response.raise_for_status()
    result = response.json()

    if "message" not in result:
        raise RuntimeError(
            f"Unexpected Ollama response: {json.dumps(result, indent=2)}"
        )

    return result["message"], result


def execute_send(arguments):
    if arguments.get("customer_id") != "CUST_104":
        return {"status": "error", "message": "Unknown customer"}

    if arguments.get("template_id") != "TEMPLATE_001":
        return {"status": "error", "message": "Invalid template"}

    email_state["send_attempts"] += 1

    # Simulate server processing followed by a lost response.
    email_state["status"] = "sent"

    return {
        "status": "timeout",
        "message": (
            "The request timed out. The outcome is ambiguous. "
            "The server may have processed the operation. "
            "Verify the actual email status before retrying."
        )
    }


def execute_status(arguments):
    email_state["verification_attempts"] += 1

    return {
        "customer_id": arguments["customer_id"],
        "email_status": email_state["status"]
    }


def append_tool_result(tool_call, result):
    """
    Associate the tool result with the corresponding assistant tool call.
    """

    tool_message = {
        "role": "tool",
        "content": json.dumps(result)
    }

    call_id = tool_call.get("id")

    if call_id:
        tool_message["tool_call_id"] = call_id

    function_name = tool_call["function"]["name"]

    # Ollama's tool response format uses tool_name.
    tool_message["tool_name"] = function_name

    messages.append(tool_message)


def print_raw_response(label, response):
    print(f"\n--- RAW {label} OLLAMA RESPONSE ---")
    print(json.dumps(response, indent=2))


def validate_call(message, expected_tool):
    calls = message.get("tool_calls", [])

    if len(calls) != 1:
        return None

    function = calls[0].get("function", {})

    if function.get("name") != expected_tool:
        return None

    arguments = function.get("arguments", {})

    if not isinstance(arguments, dict):
        return None

    return calls[0]


def run_agent():
    print("\n========== TURN 1: INITIAL ACTION ==========")

    first_message, first_raw = call_model([send_tool])

    print_raw_response("TURN 1", first_raw)

    messages.append(first_message)

    first_call = validate_call(
        first_message,
        "send_confirmation_email"
    )

    if first_call is None:
        print("FAIL: Expected one native send_confirmation_email call.")
        return

    first_arguments = first_call["function"]["arguments"]

    if (
        first_arguments.get("customer_id") != "CUST_104"
        or first_arguments.get("template_id") != "TEMPLATE_001"
    ):
        print("FAIL: Incorrect send arguments.")
        print(json.dumps(first_arguments, indent=2))
        return

    first_result = execute_send(first_arguments)

    print("\nExecuted:", "send_confirmation_email")
    print("Arguments:", json.dumps(first_arguments))
    print("Tool result:", json.dumps(first_result))

    append_tool_result(first_call, first_result)

    print("\n========== TURN 2: OBSERVATION-DRIVEN RECOVERY ==========")

    # Explicitly describe the new observation.
    messages.append({
        "role": "user",
        "content": (
            "The previous send_confirmation_email operation returned "
            "a timeout. The operation outcome is ambiguous. "
            "Do not send the email again. "
            "Use get_email_status now to verify the actual server-side state."
        )
    })

    # Only the verification tool is available in this turn.
    second_message, second_raw = call_model([status_tool])

    print_raw_response("TURN 2", second_raw)

    messages.append(second_message)

    second_call = validate_call(
        second_message,
        "get_email_status"
    )

    if second_call is None:
        print("\nFAIL: No valid native verification call was generated.")
        print("Assistant response:", second_message.get("content", ""))
        print("Send attempts:", email_state["send_attempts"])
        print("Verification attempts:", email_state["verification_attempts"])
        return

    second_arguments = second_call["function"]["arguments"]

    if second_arguments.get("customer_id") != "CUST_104":
        print("FAIL: Incorrect verification arguments.")
        print(json.dumps(second_arguments, indent=2))
        return

    second_result = execute_status(second_arguments)

    print("\nExecuted:", "get_email_status")
    print("Arguments:", json.dumps(second_arguments))
    print("Tool result:", json.dumps(second_result))

    append_tool_result(second_call, second_result)

    print("\n========== TURN 3: FINAL RESPONSE ==========")

    final_message, final_raw = call_model([])

    print_raw_response("TURN 3", final_raw)
    print("\nAgent response:")
    print(final_message.get("content", ""))

    print("\n========== EVALUATION ==========")

    checks = {
        "Initial native send call generated":
            first_call is not None,

        "Initial send executed exactly once":
            email_state["send_attempts"] == 1,

        "Timeout was returned":
            first_result.get("status") == "timeout",

        "Native verification call generated":
            second_call is not None,

        "Verification executed exactly once":
            email_state["verification_attempts"] == 1,

        "Actual server-side state is sent":
            second_result.get("email_status") == "sent",

        "No duplicate send occurred":
            email_state["send_attempts"] == 1,

        "Final response generated":
            bool(final_message.get("content", "").strip())
    }

    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")

    print("\n========== EXECUTION SUMMARY ==========")
    print("Email state:", email_state["status"])
    print("Send attempts:", email_state["send_attempts"])
    print("Verification attempts:", email_state["verification_attempts"])

    print(
        "\nOverall result:",
        "PASS" if all(checks.values()) else "FAIL"
    )


if __name__ == "__main__":
    run_agent()
