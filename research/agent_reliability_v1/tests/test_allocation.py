import unittest
from collections import Counter

from experiments.allocation import generate_balanced_allocation


AGENTS = ["agent_1", "agent_2", "agent_3"]

ROLES = {
    "E1_ONLY": ["E1"],
    "E2_ONLY": ["E2"],
    "E1_E2": ["E1", "E2"],
}


class BalancedAllocationTests(unittest.TestCase):

    def test_each_trial_assigns_each_role_exactly_once(self):
        schedule = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=17
        )

        for trial in schedule:
            assigned = [
                item["role"]
                for item in trial["assignments"].values()
            ]
            self.assertCountEqual(assigned, list(ROLES))

    def test_each_agent_receives_each_role_six_or_seven_times(self):
        schedule = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=17
        )

        counts = {agent: Counter() for agent in AGENTS}

        for trial in schedule:
            for agent, assignment in trial["assignments"].items():
                counts[agent][assignment["role"]] += 1

        for agent in AGENTS:
            self.assertEqual(
                sorted(counts[agent].values()),
                [6, 7, 7],
            )

    def test_each_role_is_assigned_twenty_times(self):
        schedule = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=17
        )

        counts = Counter(
            assignment["role"]
            for trial in schedule
            for assignment in trial["assignments"].values()
        )

        self.assertEqual(
            counts,
            Counter({role: 20 for role in ROLES}),
        )

    def test_same_seed_reproduces_schedule(self):
        first = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=42
        )
        second = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=42
        )

        self.assertEqual(first, second)

    def test_different_seed_changes_schedule(self):
        first = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=1
        )
        second = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=2
        )

        self.assertNotEqual(first, second)

    def test_agent_receives_only_evidence_from_assigned_role(self):
        schedule = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=17
        )

        for trial in schedule:
            for assignment in trial["assignments"].values():
                self.assertEqual(
                    assignment["evidence_ids"],
                    ROLES[assignment["role"]],
                )

    def test_trial_ids_are_unique_and_ordered(self):
        schedule = generate_balanced_allocation(
            AGENTS, ROLES, trial_count=20, seed=17
        )

        self.assertEqual(
            [trial["trial_id"] for trial in schedule],
            [f"trial_{i:03d}" for i in range(1, 21)],
        )

    def test_rejects_invalid_agent_or_role_counts(self):
        with self.assertRaises(ValueError):
            generate_balanced_allocation(AGENTS[:2], ROLES)

        with self.assertRaises(ValueError):
            generate_balanced_allocation(
                AGENTS,
                {"E1_ONLY": ["E1"], "E2_ONLY": ["E2"]},
            )

    def test_rejects_nonpositive_trial_count(self):
        with self.assertRaises(ValueError):
            generate_balanced_allocation(
                AGENTS, ROLES, trial_count=0
            )


if __name__ == "__main__":
    unittest.main()
