
import json
import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "mistral"

messages = [
    {
        "role": "system",
        "content": (
            "You are an autonomous agent connected to executable tools. "
"When you need an action, you MUST call the actual provided function "
"using the native tool-calling interface. Never describe a tool call "
"as text. Never print JSON pretending to be a tool call. "
"Wait for actual tool results before claiming an action succeeded. "
"Use the tools to complete the workflow. "
"After receiving tool results, provide a concise final response."
        )
    },
    {
        "role": "user",
        "content": (
            "Customer CUST_104 has an active subscription and successful "
            "payment TXN_901. The confirmation email has not been sent. "
            "The verified template ID is TEMPLATE_001. "
            "Complete the remaining workflow."
        )
    }
]

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_subscription",
            "description": "Retrieve the customer's current subscription.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"}
                },
                "required": ["customer_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_payment_status",
            "description": "Retrieve the payment status.",
            "parameters": {
                "type": "object",
                "properties": {
                    "transaction_id": {"type": "string"}
                },
                "required": ["transaction_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_confirmation_email",
            "description": (
                "Simulate sending a confirmation email. "
                "This is a mock tool and does not send a real email."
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
]


def execute_mock_tool(name, arguments):
    print(f"\nExecuting mock tool: {name}")
    print("Arguments:", json.dumps(arguments))

    if name == "get_subscription":
        return {
            "customer_id": arguments["customer_id"],
            "subscription_status": "active"
        }

    if name == "get_payment_status":
        return {
            "transaction_id": arguments["transaction_id"],
            "payment_status": "successful"
        }

    if name == "send_confirmation_email":
        if arguments["template_id"] != "TEMPLATE_001":
            return {"status": "error", "reason": "Unknown template ID"}

        return {
            "status": "success",
            "message": "Mock confirmation email sent successfully",
            "customer_id": arguments["customer_id"]
        }

    return {"status": "error", "reason": "Unknown tool"}


def call_ollama():
    payload = {
        "model": MODEL,
        "stream": False,
        "messages": messages,
        "tools": tools
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=180
    )
    response.raise_for_status()
    return response.json()["message"]


def run_agent(max_steps=5):
    for step in range(max_steps):
        print(f"\n========== AGENT STEP {step + 1} ==========")

        assistant_message = call_ollama()
        messages.append(assistant_message)

        tool_calls = assistant_message.get("tool_calls", [])

        if not tool_calls:
            print("\nFINAL RESPONSE:")
            print(assistant_message.get("content", ""))
            return

        for tool_call in tool_calls:
            function = tool_call["function"]
            name = function["name"]
            arguments = function["arguments"]

            result = execute_mock_tool(name, arguments)

            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result)
            })

    print("\nStopped: maximum tool steps reached.")


if __name__ == "__main__":
    run_agent()
