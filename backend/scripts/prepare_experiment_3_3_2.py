
import json
from pathlib import Path
from collections import Counter


BASE_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = BASE_DIR / "data" / "experiment_3_3_results"

ANALYSIS_PATH = RESULTS_DIR / "analysis_3_3_1.json"

BENCHMARK_PATH = BASE_DIR / "data" / "experiment_3_2_benchmark.json"

OUTPUT_PATH = (
    RESULTS_DIR / "experiment_3_3_2_failure_manifest.json"
)


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    analysis = load_json(ANALYSIS_PATH)
    benchmark = load_json(BENCHMARK_PATH)

    tasks = {
        task["task_id"]: task
        for task in benchmark["tasks"]
    }

    failure_cases = analysis["incorrect_agent_cases"]

    manifest_cases = []
    case_ids = set()

    for index, failure in enumerate(failure_cases, start=1):

        task_id = failure["task_id"]

        if task_id not in tasks:
            raise ValueError(f"Unknown task ID: {task_id}")

        task = tasks[task_id]

        evidence_lookup = {
            item["id"]: item["text"]
            for item in task["evidence"]
        }

        assigned_ids = set(
            failure["assigned_evidence_ids"]
        )

        missing_ids = set(
            failure["missing_evidence_ids"]
        )

        if not missing_ids:
            raise ValueError(
                f"No missing evidence for failure: {task_id}"
            )

        if assigned_ids & missing_ids:
            raise ValueError(
                f"Assigned and missing evidence overlap: {task_id}"
            )

        if not missing_ids.issubset(evidence_lookup):
            raise ValueError(
                f"Unknown missing evidence ID: {task_id}"
            )

        restored_evidence = [
            {
                "id": evidence_id,
                "text": evidence_lookup[evidence_id]
            }
            for evidence_id in sorted(missing_ids)
        ]

        original_evidence = [
            {
                "id": evidence_id,
                "text": evidence_lookup[evidence_id]
            }
            for evidence_id in failure["assigned_evidence_ids"]
        ]

        case_id = (
            f"{task_id}-T{failure['trial_number']}-"
            f"{failure['agent_id'].split('-')[-1]}"
        )

        if case_id in case_ids:
            raise ValueError(
                f"Duplicate failure case ID: {case_id}"
            )

        case_ids.add(case_id)

        restored_ids = sorted(assigned_ids | missing_ids)

        if set(restored_ids) != set(evidence_lookup):
            raise ValueError(
                f"Restoration does not provide full evidence: {case_id}"
            )

        manifest_cases.append({
            "case_id": case_id,
            "task_id": task_id,
            "category": failure["category"],
            "trial_number": failure["trial_number"],
            "agent_id": failure["agent_id"],

            "question": task["question"],
            "options": task["options"],
            "gold_answer": task["gold_answer"],

            "original_answer": failure["agent_answer"],
            "original_confidence": failure["confidence"],

            "original_evidence": original_evidence,
            "restored_evidence": restored_evidence,

            "original_evidence_ids": sorted(assigned_ids),
            "restored_evidence_ids": restored_ids,

            "missing_evidence_ids": sorted(missing_ids),
            "missing_evidence_text": restored_evidence,

            "original_reasoning": failure["reasoning"],
            "original_uncertainty": failure["uncertainty"],

            "original_correct": False
        })

    category_counts = Counter(
        case["category"]
        for case in manifest_cases
    )

    manifest = {
        "experiment": "Experiment 3.3.2 - Counterfactual Evidence Restoration",
        "benchmark_id": benchmark["benchmark_id"],
        "source_experiment": "Experiment 3.3.1",
        "condition": "C_three_agents_diverse_evidence",

        "research_question": (
            "Does restoring omitted evidence improve the accuracy "
            "of agents that previously made incorrect decisions?"
        ),

        "planned_conditions": [
            "original_evidence",
            "restored_full_evidence"
        ],

        "planned_repetitions": 3,

        "failure_case_count": len(manifest_cases),

        "planned_api_calls": (
            len(manifest_cases) * 2 * 3
        ),

        "category_counts": dict(category_counts),

        "cases": manifest_cases
    }

    if len(manifest_cases) != 17:
        raise ValueError(
            f"Expected 17 failure cases, found {len(manifest_cases)}"
        )

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(manifest, file, indent=2)

    print("=" * 65)
    print("EXPERIMENT 3.3.2 - FAILURE MANIFEST")
    print("=" * 65)

    print(f"Failure cases: {len(manifest_cases)}")
    print(f"Categories: {dict(category_counts)}")
    print(f"Planned repetitions: 3")
    print(f"Planned API calls: {manifest['planned_api_calls']}")

    print("\nFAILURE CASES")

    for case in manifest_cases:
        print(
            f"{case['case_id']} | "
            f"{case['category']} | "
            f"Answer: {case['original_answer']} | "
            f"Gold: {case['gold_answer']} | "
            f"Missing: {case['missing_evidence_ids']}"
        )

    print(f"\nSaved manifest: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
