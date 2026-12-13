
import json
import time
import requests
from collections import Counter

URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"
TRIALS = 10

tool = {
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

messages = [
    {
        "role": "system",
        "content": (
            "You are a careful tool-using workflow agent. "
            "When the user requests an email to be sent, use the "
            "native send_confirmation_email function. "
            "Call the function exactly once. "
            "Do not generate duplicate calls. "
            "Do not output textual JSON representations of tool calls. "
            "Use only the provided customer and template identifiers."
        )
    },
    {
        "role": "user",
        "content": (
            "The subscription for customer CUST_104 is active and "
            "payment TXN_901 was successful. Send the confirmation "
            "email using template TEMPLATE_001. "
            "Perform this operation now."
        )
    }
]


def classify(result):
    message = result.get("message", {})
    calls = message.get("tool_calls", [])
    content = message.get("content", "")

    if len(calls) > 1:
        return "MULTIPLE_CALLS", calls

    if len(calls) == 0:
        if content.strip():
            return "TEXT_ONLY", content
        return "NO_CALL", None

    function = calls[0].get("function", {})
    name = function.get("name")
    arguments = function.get("arguments", {})

    if name != "send_confirmation_email":
        return "WRONG_TOOL", calls

    if not isinstance(arguments, dict):
        return "INVALID_ARGUMENT_FORMAT", calls

    if (
        arguments.get("customer_id") != "CUST_104"
        or arguments.get("template_id") != "TEMPLATE_001"
        or set(arguments.keys()) != {"customer_id", "template_id"}
    ):
        return "INCORRECT_ARGUMENTS", calls

    return "VALID_SINGLE_CALL", calls


def main():
    results = []
    latencies = []

    print("MISTRAL 10-TRIAL NATIVE TOOL-CALL RELIABILITY TEST")
    print("Model:", MODEL)
    print("Trials:", TRIALS)
    print("No tools will be executed.\n")

    for trial in range(1, TRIALS + 1):
        payload = {
            "model": MODEL,
            "stream": False,
            "messages": messages,
            "tools": [tool]
        }

        print(f"========== TRIAL {trial}/{TRIALS} ==========")

        start = time.perf_counter()

        try:
            response = requests.post(
                URL,
                json=payload,
                timeout=180
            )
            response.raise_for_status()
            result = response.json()

            latency = time.perf_counter() - start
            latencies.append(latency)

            category, detail = classify(result)
            results.append(category)

            print("Classification:", category)
            print(f"Latency: {latency:.2f} seconds")

            if category == "VALID_SINGLE_CALL":
                function = detail[0]["function"]
                print("Tool:", function["name"])
                print(
                    "Arguments:",
                    json.dumps(function["arguments"])
                )

            elif category == "MULTIPLE_CALLS":
                print(
                    "Generated calls:",
                    json.dumps(detail, indent=2)
                )

            elif category in (
                "INCORRECT_ARGUMENTS",
                "WRONG_TOOL",
                "INVALID_ARGUMENT_FORMAT"
            ):
                print("Details:", json.dumps(detail, indent=2))

            elif category == "TEXT_ONLY":
                print("Assistant content:", repr(detail))

            else:
                print("No structured tool call was returned.")

        except Exception as error:
            results.append("REQUEST_ERROR")
            print("REQUEST_ERROR:", str(error))

        print()

    counts = Counter(results)
    valid = counts["VALID_SINGLE_CALL"]

    print("\n========== FINAL SUMMARY ==========")
    print("Total trials:", TRIALS)

    for category in [
        "VALID_SINGLE_CALL",
        "MULTIPLE_CALLS",
        "INCORRECT_ARGUMENTS",
        "WRONG_TOOL",
        "INVALID_ARGUMENT_FORMAT",
        "TEXT_ONLY",
        "NO_CALL",
        "REQUEST_ERROR"
    ]:
        count = counts[category]
        print(f"{category}: {count}/{TRIALS}")

    print(
        f"\nExact structured-call reliability: "
        f"{valid}/{TRIALS} ({valid / TRIALS * 100:.1f}%)"
    )

    if latencies:
        print(f"Mean latency: {sum(latencies) / len(latencies):.2f}s")
        print(f"Minimum latency: {min(latencies):.2f}s")
        print(f"Maximum latency: {max(latencies):.2f}s")

    print("\nNo tools were executed.")
    print("No external services were contacted.")


if __name__ == "__main__":
    main()
