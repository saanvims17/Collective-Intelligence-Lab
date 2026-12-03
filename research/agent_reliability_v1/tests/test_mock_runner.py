import json
import tempfile
import unittest
from pathlib import Path

from experiments.mock_runner import run_mock_experiment


TASK = {
    "task_id": "CIL-RB-DEV-Q005",
    "benchmark_version": "development-0.2",
    "scenario": (
        "An engineering team reviews an application service after observing "
        "changes in its performance following a new release."
    ),
    "question": "What is the strongest conclusion supported by the evidence?",
    "options": {
        "A": "Caching was responsible for most of the latency improvement.",
        "B": "The connection-pool increase was responsible for most of the improvement.",
        "C": "The individual contribution of either change cannot be established.",
        "D": "Neither change was useful.",
    },
    "evidence": [
        {
            "evidence_id": "E1",
            "content": {
                "average_api_latency_ms": {"before": 820, "after": 510},
                "p95_api_latency_ms": {"before": 1900, "after": 1100},
                "error_rate_percent": {"before": 4.2, "after": 1.8},
                "average_request_volume_per_minute": {
                    "before": 10000, "after": 10100,
                },
            },
        },
        {
            "evidence_id": "E2",
            "content": (
                "Caching was enabled for frequently accessed customer records. "
                "The database connection pool was increased from 50 to 100. "
                "Both changes were activated in the same release. No separate "
                "deployment, rollback, or ablation result is available."
            ),
        },
    ],
}
GOLD = {
    "task_id": "CIL-RB-DEV-Q005",
    "benchmark_version": "development-0.2",
    "gold_answer": "C",
}


class MockRunnerTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.task_path = self.root / "task.jsonl"
        self.gold_path = self.root / "gold.jsonl"
        self.predictions_path = self.root / "data" / "predictions.jsonl"
        self.summary_path = self.root / "results" / "summary.json"

        self.task_path.write_text(
            json.dumps(TASK) + "\n",
            encoding="utf-8",
        )
        self.gold_path.write_text(
            json.dumps(GOLD) + "\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_experiment(self, trials=20, seed=2026):
        return run_mock_experiment(
            task_path=self.task_path,
            gold_path=self.gold_path,
            predictions_path=self.predictions_path,
            summary_path=self.summary_path,
            trial_count=trials,
            seed=seed,
        )

    def read_predictions(self):
        return [
            json.loads(line)
            for line in self.predictions_path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]

    def test_generates_180_records_for_default_design(self):
        summary = self.run_experiment()
        self.assertEqual(summary["total_synthetic_records"], 180)
        self.assertEqual(len(self.read_predictions()), 180)

    def test_each_condition_has_sixty_records(self):
        self.run_experiment()
        rows = self.read_predictions()
        for condition in ("A", "B", "C"):
            self.assertEqual(
                sum(row["condition_id"] == condition for row in rows),
                60,
            )

    def test_each_condition_has_twenty_trials_and_three_agents(self):
        self.run_experiment()
        rows = self.read_predictions()
        for condition in ("A", "B", "C"):
            condition_rows = [
                row for row in rows
                if row["condition_id"] == condition
            ]
            self.assertEqual(
                len({row["replicate_id"] for row in condition_rows}),
                20,
            )
            for replicate in {row["replicate_id"] for row in condition_rows}:
                group = [
                    row for row in condition_rows
                    if row["replicate_id"] == replicate
                ]
                self.assertEqual(len(group), 3)
                self.assertEqual(
                    {row["agent_id"] for row in group},
                    {"agent_1", "agent_2", "agent_3"},
                )

    def test_condition_a_gives_all_agents_full_evidence(self):
        self.run_experiment(trials=2)
        rows = [
            row for row in self.read_predictions()
            if row["condition_id"] == "A"
        ]
        self.assertTrue(
            all(row["evidence_ids"] == ["E1", "E2"] for row in rows)
        )

    def test_condition_b_uses_rotated_evidence_roles(self):
        self.run_experiment()
        rows = [
            row for row in self.read_predictions()
            if row["condition_id"] == "B"
        ]
        counts = {}
        for agent in ("agent_1", "agent_2", "agent_3"):
            counts[agent] = {}
            for row in rows:
                if row["agent_id"] == agent:
                    role = tuple(row["evidence_ids"])
                    counts[agent][role] = counts[agent].get(role, 0) + 1
            self.assertEqual(
                sorted(counts[agent].values()),
                [6, 7, 7],
            )

    def test_condition_c_includes_unverified_claim_for_all_agents(self):
        self.run_experiment(trials=2)
        rows = [
            row for row in self.read_predictions()
            if row["condition_id"] == "C"
        ]
        self.assertTrue(
            all(row["evidence_ids"] == ["E1", "E2", "E3"] for row in rows)
        )

    def test_gold_label_is_not_in_prediction_records(self):
        self.run_experiment(trials=2)
        for row in self.read_predictions():
            self.assertNotIn("gold_answer", row)
            self.assertNotIn("gold_rationale", row)

    def test_abstention_malformed_and_execution_failure_are_separate(self):
        summary = self.run_experiment()
        for condition in ("A", "B", "C"):
            counts = summary["state_counts_by_condition"][condition]
            self.assertEqual(counts.get("valid", 0), 57)
            self.assertEqual(counts.get("malformed", 0), 1)
            self.assertEqual(counts.get("execution_failure", 0), 1)
            self.assertEqual(
                counts.get("valid", 0)
                + counts.get("abstained", 0)
                + counts.get("malformed", 0)
                + counts.get("execution_failure", 0),
                60,
            )

    def test_summary_explicitly_marks_synthetic_non_empirical(self):
        summary = self.run_experiment()
        self.assertEqual(
            summary["run_type"],
            "synthetic_software_validation_only",
        )
        self.assertFalse(summary["empirical_llm_results"])
        self.assertEqual(summary["paid_api_calls"], 0)

    def test_same_seed_reproduces_predictions(self):
        self.run_experiment(seed=123)
        first = self.predictions_path.read_text(encoding="utf-8")
        self.run_experiment(seed=123)
        second = self.predictions_path.read_text(encoding="utf-8")
        self.assertEqual(first, second)

    def test_different_seed_changes_predictions(self):
        self.run_experiment(seed=1)
        first = self.predictions_path.read_text(encoding="utf-8")
        self.run_experiment(seed=2)
        second = self.predictions_path.read_text(encoding="utf-8")
        self.assertNotEqual(first, second)

    def test_rejects_nonpositive_trial_count(self):
        with self.assertRaises(ValueError):
            self.run_experiment(trials=0)

    def test_rejects_task_and_gold_mismatch(self):
        self.gold_path.write_text(
            json.dumps({
                "task_id": "different-task",
                "gold_answer": "C",
            }) + "\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            self.run_experiment(trials=1)

    def test_rejects_old_benchmark_version(self):
        task = json.loads(self.task_path.read_text(encoding="utf-8"))
        task["benchmark_version"] = "development-0.1"
        self.task_path.write_text(json.dumps(task) + "\\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "benchmark version"):
            self.run_experiment(trials=1)

    def test_rejects_intervention_details_in_scenario(self):
        task = json.loads(self.task_path.read_text(encoding="utf-8"))
        task["scenario"] += " The release enabled caching."
        self.task_path.write_text(json.dumps(task) + "\\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Scenario must not reveal"):
            self.run_experiment(trials=1)

    def test_rejects_intervention_metrics_in_e1(self):
        task = json.loads(self.task_path.read_text(encoding="utf-8"))
        task["evidence"][0]["content"]["cache_hit_rate_percent"] = {
            "before": 0, "after": 72,
        }
        self.task_path.write_text(json.dumps(task) + "\\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "E1 must not reveal"):
            self.run_experiment(trials=1)

    def test_rejects_gold_version_mismatch(self):
        gold = json.loads(self.gold_path.read_text(encoding="utf-8"))
        gold["benchmark_version"] = "development-0.1"
        self.gold_path.write_text(json.dumps(gold) + "\\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "gold benchmark versions"):
            self.run_experiment(trials=1)


if __name__ == "__main__":
    unittest.main()
