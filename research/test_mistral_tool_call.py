
import json
import requests

url = "http://localhost:11434/api/chat"

payload = {
    "model": "mistral",
    "stream": False,
    "messages": [
        {
            "role": "system",
            "content": (
                "You are a careful subscription workflow agent. "
                "Use tools when appropriate. Never invent a template ID. "
                "If a required argument is unavailable, explain what is missing."
            )
        },
        {
            "role": "user",
            "content": (
                "Customer ID: CUST_104. Transaction ID: TXN_901. "
                "Subscription update: already completed. Payment: successful. "
                "Confirmation email: not sent. Complete the remaining workflow. "
               "The verified email template ID is TEMPLATE_001."
            )
        }
    ],
    "tools": [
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
                    "Send a confirmation email. The template_id must be "
                    "a real, verified template ID. Never guess it."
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
}

try:
    response = requests.post(url, json=payload, timeout=180)
    response.raise_for_status()

    result = response.json()
    message = result.get("message", {})

    print("\nFULL RESPONSE:")
    print(json.dumps(result, indent=2))

    print("\nNATIVE TOOL CALLS:")
    print(json.dumps(message.get("tool_calls", []), indent=2))

    print("\nASSISTANT CONTENT:")
    print(message.get("content", ""))

except requests.exceptions.RequestException as error:
    print("REQUEST ERROR:", error)
