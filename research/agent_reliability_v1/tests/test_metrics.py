import unittest

from src.metrics import analyze_predictions


class ReliabilityMetricTests(unittest.TestCase):
    def setUp(self):
        self.gold = {"t1": "A", "t2": "B", "t3": "C", "t4": "D"}

    def test_pairwise_joint_failure_and_excess(self):
        outcomes = {"t1": ("B", "C"), "t2": ("A", "C"), "t3": ("C", "C"), "t4": ("D", "D")}
        rows = []
        for task, (a, b) in outcomes.items():
            rows += [
                {"task_id": task, "replicate_id": "r1", "agent_id": "a1", "predicted_answer": a},
                {"task_id": task, "replicate_id": "r1", "agent_id": "a2", "predicted_answer": b},
            ]
        pair = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertEqual(pair["observed_joint_failure_rate"], 0.5)
        self.assertEqual(pair["independence_expected_joint_failure_rate"], 0.25)
        self.assertEqual(pair["excess_joint_failure"], 0.25)
        self.assertEqual(pair["double_fault_count"], 2)

    
def test_pairwise_error_rate_fields_use_actual_agent_ids(self):
    rows = []

    outcomes = {
        "t1": {"agent_1": "A", "agent_2": "B", "agent_3": "C"},
        "t2": {"agent_1": "B", "agent_2": "B", "agent_3": "A"},
        "t3": {"agent_1": "C", "agent_2": "A", "agent_3": "C"},
        "t4": {"agent_1": "D", "agent_2": "D", "agent_3": "A"},
    }

    for task, answers in outcomes.items():
        for agent, answer in answers.items():
            rows.append({
                "task_id": task,
                "replicate_id": "r1",
                "agent_id": agent,
                "predicted_answer": answer,
            })

    pairs = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]

    expected_pairs = {
        "agent_1|agent_2": ("agent_1", "agent_2"),
        "agent_1|agent_3": ("agent_1", "agent_3"),
        "agent_2|agent_3": ("agent_2", "agent_3"),
    }

    self.assertEqual(set(pairs), set(expected_pairs))

    for pair_key, (agent_a, agent_b) in expected_pairs.items():
        with self.subTest(pair=pair_key):
            pair = pairs[pair_key]

            actual_fields = {
                key.removesuffix("_error_rate_on_matched_answers")
                for key in pair
                if key.endswith("_error_rate_on_matched_answers")
            }

            self.assertEqual(actual_fields, {agent_a, agent_b})
            self.assertIn(
                f"{agent_a}_error_rate_on_matched_answers", pair
            )
            self.assertIn(
                f"{agent_b}_error_rate_on_matched_answers", pair
            )

    def test_majority_accuracy_and_ties(self):
        rows = []
        for agent, answer in (("a1", "A"), ("a2", "A"), ("a3", "B")):
            rows.append({"task_id": "t1", "replicate_id": "r1", "agent_id": agent, "predicted_answer": answer})
        for agent, answer in (("a1", "A"), ("a2", "B"), ("a3", "C")):
            rows.append({"task_id": "t2", "replicate_id": "r1", "agent_id": agent, "predicted_answer": answer})
        c = analyze_predictions(rows, self.gold, expected_agents=3)["collective"]
        self.assertEqual(c["strict_majority_groups_with_decision"], 1)
        self.assertEqual(c["strict_majority_correct"], 1)
        self.assertEqual(c["ties_or_no_strict_majority"], 1)
        self.assertEqual(c["strict_majority_accuracy_when_decision"], 1.0)

    def test_phi_undefined_when_error_variance_zero(self):
        rows = []
        for task, answer in (("t1", "A"), ("t2", "B"), ("t3", "C"), ("t4", "D")):
            rows += [
                {"task_id": task, "replicate_id": "r1", "agent_id": "a1", "predicted_answer": answer},
                {"task_id": task, "replicate_id": "r1", "agent_id": "a2", "predicted_answer": answer},
            ]
        pair = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertIsNone(pair["error_phi_correlation"])

    def test_duplicate_agent_is_flagged(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "B"},
        ]
        self.assertEqual(len(analyze_predictions(rows, self.gold)["invalid_rows"]), 1)

    def test_groups_below_expected_cohort_are_incomplete(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "A"},
        ]
        c = analyze_predictions(rows, self.gold, expected_agents=3)["collective"]
        self.assertEqual(c["incomplete_groups"], 1)
        self.assertEqual(c["strict_majority_groups_with_decision"], 0)
        self.assertFalse(c["group_details"][0]["group_complete"])

    def test_abstention_is_not_incorrect_and_reduces_coverage(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "ABSTAIN"},
        ]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertEqual(a["correct"], 1)
        self.assertEqual(a["incorrect"], 0)
        self.assertEqual(a["abstained"], 1)
        self.assertEqual(a["accuracy_among_valid_answers"], 1.0)
        self.assertEqual(a["coverage"], 0.5)

    def test_two_answers_and_one_abstention_form_three_agent_majority(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "C"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "C"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a3", "predicted_answer": "ABSTAIN"},
        ]
        c = analyze_predictions(rows, self.gold, expected_agents=3)["collective"]
        self.assertEqual(c["strict_majority_groups_with_decision"], 1)
        self.assertEqual(c["group_details"][0]["strict_majority_answer"], "C")
        self.assertTrue(c["group_details"][0]["group_complete"])

    def test_abstention_is_excluded_from_pairwise_error_metrics(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "ABSTAIN"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "B"},
        ]
        pair = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertEqual(pair["matched_valid_answer_observations"], 1)
        self.assertEqual(pair["one_abstained_observations"], 1)
        self.assertEqual(pair["observed_joint_failure_rate"], 0.0)

    def test_execution_failure_is_not_scored_as_incorrect(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "execution_status": "failed", "error": "timeout"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a3", "predicted_answer": "A"},
        ]
        result = analyze_predictions(rows, self.gold, expected_agents=3)
        self.assertEqual(result["individual"]["a1"]["execution_failures"], 1)
        self.assertEqual(result["individual"]["a1"]["incorrect"], 0)
        self.assertEqual(result["collective"]["incomplete_groups"], 1)
        self.assertEqual(result["collective"]["strict_majority_groups_with_decision"], 0)

    def test_malformed_output_is_separate_from_wrong_answer(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "Option A is correct"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a3", "predicted_answer": "A"},
        ]
        result = analyze_predictions(rows, self.gold, expected_agents=3)
        self.assertEqual(result["individual"]["a1"]["malformed_outputs"], 1)
        self.assertEqual(result["individual"]["a1"]["incorrect"], 0)
        self.assertEqual(result["collective"]["strict_majority_groups_with_decision"], 1)
        self.assertEqual(result["collective"]["group_details"][0]["strict_majority_answer"], "A")

    def test_legacy_rows_without_execution_status_are_successful(self):
        rows = [{"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"}]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertEqual(a["correct"], 1)
        self.assertEqual(a["execution_success_rate"], 1.0)


    def test_three_coverage_metrics_separate_abstention_malformed_and_failure(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "ABSTAIN"},
            {"task_id": "t3", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "Option C"},
            {"task_id": "t4", "replicate_id": "r1", "agent_id": "a1", "execution_status": "failed"},
        ]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertAlmostEqual(a["selective_answer_coverage"], 1 / 3)
        self.assertAlmostEqual(a["overall_answer_coverage"], 1 / 4)
        self.assertAlmostEqual(a["execution_success_rate"], 3 / 4)
        self.assertEqual(a["coverage"], a["selective_answer_coverage"])

    def test_zero_successful_executions_has_no_selective_coverage(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "execution_status": "failed"}
        ]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertIsNone(a["selective_answer_coverage"])
        self.assertEqual(a["overall_answer_coverage"], 0.0)
        self.assertEqual(a["execution_success_rate"], 0.0)

    def test_zero_valid_answers_has_zero_overall_coverage(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "ABSTAIN"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A maybe"},
        ]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertEqual(a["selective_answer_coverage"], 0.0)
        self.assertEqual(a["overall_answer_coverage"], 0.0)
        self.assertEqual(a["execution_success_rate"], 1.0)

    def test_all_successful_valid_answers_have_full_coverage(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "B"},
        ]
        a = analyze_predictions(rows, self.gold)["individual"]["a1"]
        self.assertEqual(a["selective_answer_coverage"], 1.0)
        self.assertEqual(a["overall_answer_coverage"], 1.0)
        self.assertEqual(a["execution_success_rate"], 1.0)

    def test_empty_attempt_set_reports_undefined_rates(self):
        result = analyze_predictions([], self.gold)
        self.assertEqual(result["individual"], {})


    def test_exact_wrong_answer_overlap_is_conditional_on_double_faults(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "B"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "B"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "C"},
            {"task_id": "t2", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "D"},
        ]
        pair = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertEqual(pair["double_fault_count"], 2)
        self.assertEqual(pair["same_wrong_answer_count"], 1)
        self.assertEqual(pair["exact_wrong_answer_overlap_rate_given_both_wrong"], 0.5)

    def test_exact_wrong_answer_overlap_is_undefined_without_double_faults(self):
        rows = [
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a1", "predicted_answer": "A"},
            {"task_id": "t1", "replicate_id": "r1", "agent_id": "a2", "predicted_answer": "B"},
        ]
        pair = analyze_predictions(rows, self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertEqual(pair["double_fault_count"], 0)
        self.assertIsNone(pair["exact_wrong_answer_overlap_rate_given_both_wrong"])


if __name__ == "__main__":
    unittest.main()
