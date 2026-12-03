import json
import unittest

from src.response_parser import parse_agent_response


def response(answer="C", confidence=0.85, justification="Evidence supports this answer."):
    return json.dumps({
        "answer": answer,
        "confidence": confidence,
        "justification": justification,
    })


class ResponseParserTests(unittest.TestCase):

    def test_parses_valid_answer(self):
        parsed = parse_agent_response(response())
        self.assertEqual(parsed["predicted_answer"], "C")
        self.assertEqual(parsed["confidence"], 0.85)
        self.assertEqual(parsed["parse_status"], "valid")

    def test_normalizes_answer_case_and_whitespace(self):
        parsed = parse_agent_response(response(" c "))
        self.assertEqual(parsed["predicted_answer"], "C")

    def test_parses_abstention(self):
        parsed = parse_agent_response(response("ABSTAIN"))
        self.assertEqual(parsed["predicted_answer"], "ABSTAIN")
        self.assertEqual(parsed["parse_status"], "valid")

    def test_preserves_raw_response(self):
        raw = response()
        parsed = parse_agent_response(raw)
        self.assertEqual(parsed["raw_response"], raw)

    def test_rejects_invalid_json(self):
        parsed = parse_agent_response('{"answer":')
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_extra_prose(self):
        parsed = parse_agent_response(
            'Here is my answer: ' + response()
        )
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_markdown_code_fence(self):
        parsed = parse_agent_response("```json\n" + response() + "\n```")
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_non_object_json(self):
        parsed = parse_agent_response('["C", 0.8, "reason"]')
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_missing_field(self):
        raw = json.dumps({"answer": "C", "confidence": 0.8})
        parsed = parse_agent_response(raw)
        self.assertIn("Missing required field", parsed["parse_error"])

    def test_rejects_unexpected_field(self):
        raw = response()[:-1] + ',"extra":"value"}'
        parsed = parse_agent_response(raw)
        self.assertIn("Unexpected field", parsed["parse_error"])

    def test_rejects_duplicate_json_keys(self):
        raw = (
            '{"answer":"A","answer":"C","confidence":0.8,'
            '"justification":"reason"}'
        )
        parsed = parse_agent_response(raw)
        self.assertIn("Duplicate JSON key", parsed["parse_error"])

    def test_rejects_invalid_answer(self):
        parsed = parse_agent_response(response("E"))
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_boolean_confidence(self):
        parsed = parse_agent_response(response(confidence=True))
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_confidence_outside_range(self):
        parsed = parse_agent_response(response(confidence=1.1))
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_non_finite_confidence(self):
        parsed = parse_agent_response(
            '{"answer":"C","confidence":NaN,"justification":"reason"}'
        )
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_empty_justification(self):
        parsed = parse_agent_response(response(justification="  "))
        self.assertEqual(parsed["parse_status"], "malformed")

    def test_rejects_empty_or_non_string_response(self):
        for raw in ("", "   ", None):
            parsed = parse_agent_response(raw)
            self.assertEqual(parsed["parse_status"], "malformed")


if __name__ == "__main__":
    unittest.main()
