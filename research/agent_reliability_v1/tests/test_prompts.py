import json
import unittest

from src.prompts import SYSTEM_PROMPT, build_user_prompt


TASK = {
    "task_id": "CIL-RB-DEV-Q005",
    "benchmark_version": "development-0.2",
    "scenario": "An engineering team reviews application performance.",
    "question": "What is the strongest conclusion supported?",
    "options": {
        "A": "Caching caused most of the improvement.",
        "B": "The connection pool caused most of the improvement.",
        "C": "Individual causal contributions cannot be established.",
        "D": "Neither change was useful.",
    },
    "evidence": [
        {"evidence_id": "E1", "content": {"latency_before": 820, "latency_after": 510}},
        {"evidence_id": "E2", "content": "Caching and pool changes occurred in the same release."},
    ],
}


def prompt_payload(prompt):
    json_start = prompt.index("{")
    return json.loads(prompt[json_start:])


class PromptBuilderTests(unittest.TestCase):

    def test_system_prompt_is_neutral_and_shared(self):
        self.assertIn("independent reasoning agent", SYSTEM_PROMPT)
        self.assertIn("Do not communicate with other agents.", SYSTEM_PROMPT)
        self.assertNotIn("causal attribution", SYSTEM_PROMPT.lower())
        self.assertNotIn("correlation", SYSTEM_PROMPT.lower())
        self.assertNotIn("confounding", SYSTEM_PROMPT.lower())

    def test_agent_receives_only_assigned_evidence(self):
        payload = prompt_payload(build_user_prompt(TASK, ["E1"]))
        self.assertEqual(
            [item["evidence_id"] for item in payload["assigned_evidence"]],
            ["E1"],
        )
        self.assertNotIn("E2", json.dumps(payload["assigned_evidence"]))

    def test_agent_receives_both_evidence_items_when_assigned(self):
        payload = prompt_payload(build_user_prompt(TASK, ["E1", "E2"]))
        self.assertEqual(
            [item["evidence_id"] for item in payload["assigned_evidence"]],
            ["E1", "E2"],
        )

    def test_unverified_claim_is_added_only_when_assigned(self):
        claim = {
            "evidence_id": "E3",
            "source_type": "unverified_internal_incident_note",
            "content": "Caching alone caused the latency improvement.",
        }
        without_claim = prompt_payload(build_user_prompt(TASK, ["E1", "E2"]))
        with_claim = prompt_payload(build_user_prompt(TASK, ["E1", "E2"], [claim]))
        self.assertNotIn("E3", json.dumps(without_claim["assigned_evidence"]))
        self.assertIn("E3", [
            item["evidence_id"] for item in with_claim["assigned_evidence"]
        ])

    def test_rejects_unknown_evidence(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            build_user_prompt(TASK, ["E99"])

    def test_rejects_duplicate_assigned_evidence(self):
        with self.assertRaisesRegex(ValueError, "Duplicate evidence"):
            build_user_prompt(TASK, ["E1", "E1"])

    def test_rejects_duplicate_additional_evidence(self):
        claim = {"evidence_id": "E1", "content": "duplicate"}
        with self.assertRaisesRegex(ValueError, "Duplicate or pre-existing"):
            build_user_prompt(TASK, ["E1"], [claim])

    def test_rejects_empty_evidence_assignment(self):
        with self.assertRaisesRegex(ValueError, "At least one evidence"):
            build_user_prompt(TASK, [])

    def test_gold_label_and_evaluation_are_not_in_prompt(self):
        payload = prompt_payload(build_user_prompt(TASK, ["E1", "E2"]))
        serialized = json.dumps(payload)
        self.assertNotIn("gold_answer", serialized)
        self.assertNotIn("gold_label", serialized)
        self.assertNotIn("evaluation", payload)

    def test_response_format_is_strict_json(self):
        payload = prompt_payload(build_user_prompt(TASK, ["E1"]))
        requirements = payload["response_requirements"]
        self.assertEqual(
            requirements["allowed_answers"],
            ["A", "B", "C", "D", "ABSTAIN"],
        )
        self.assertEqual(
            requirements["required_fields"],
            ["answer", "confidence", "justification"],
        )
        self.assertEqual(requirements["output_format"], "strict_json")


if __name__ == "__main__":
    unittest.main()
