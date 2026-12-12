
import json
import requests

URL = "http://localhost:11434/api/chat"
MODEL = "mistral"

tool = {
    "type": "function",
    "function": {
        "name": "get_email_status",
        "description": "Retrieve the actual email delivery state.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"}
            },
            "required": ["customer_id"]
        }
    }
}

payload = {
    "model": MODEL,
    "stream": False,
    "messages": [
        {
            "role": "system",
            "content": (
                "You are a tool-using agent. "
                "When the user asks for email status, "
                "you MUST call get_email_status using a native "
                "function call. Do not output a textual representation "
                "of a tool call."
            )
        },
        {
            "role": "user",
            "content": (
                "The previous email operation timed out. "
                "Verify the email status for customer CUST_104 now. "
                "Call get_email_status."
            )
        }
    ],
    "tools": [tool]
}

response = requests.post(
    URL,
    json=payload,
    timeout=180
)

response.raise_for_status()
result = response.json()

print("\n========== RAW RESPONSE ==========")
print(json.dumps(result, indent=2))

message = result.get("message", {})
calls = message.get("tool_calls", [])

print("\n========== STRUCTURED TOOL-CALL CHECK ==========")

if len(calls) == 1:
    function = calls[0]["function"]

    print("PASS: One structured tool call generated")
    print("Tool:", function["name"])
    print("Arguments:", json.dumps(function["arguments"]))

elif len(calls) > 1:
    print("FAIL: More than one tool call generated")

else:
    print("FAIL: No structured tool call generated")
    print("Assistant content:", message.get("content", ""))

print("\nDone. No tool was executed.")
