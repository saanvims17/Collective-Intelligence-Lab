
import json
from pathlib import Path


REQUIRED_CATEGORIES = {
    "financial_reasoning",
    "business_reasoning",
    "operational_reasoning",
    "evidence_conflict",
    "temporal_reasoning",
}


def validate_benchmark(benchmark: dict) -> dict:
    """
    Validate benchmark structure, task definitions,
    evidence references, answer options and reference answers.

    No LLM calls are made.
    """

    errors = []

    if not benchmark.get("benchmark_id"):
        errors.append("Missing benchmark_id.")

    if not benchmark.get("benchmark_name"):
        errors.append("Missing benchmark_name.")

    tasks = benchmark.get("tasks")

    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Benchmark must contain a non-empty tasks list.")

    task_ids = []
    category_counts = {}

    for index, task in enumerate(tasks):

        prefix = f"Task at index {index}"

        task_id = task.get("task_id")

        if not task_id:
            errors.append(f"{prefix}: Missing task_id.")
        else:
            task_ids.append(task_id)

        category = task.get("category")

        if not category:
            errors.append(f"{prefix}: Missing category.")
        else:
            category_counts[category] = (
                category_counts.get(category, 0) + 1
            )

        if not task.get("question"):
            errors.append(f"{prefix}: Missing question.")

        options = task.get("options")

        if not isinstance(options, dict) or len(options) < 2:
            errors.append(
                f"{prefix}: At least two answer options are required."
            )
        else:
            for label, description in options.items():
                if not isinstance(label, str) or not label.strip():
                    errors.append(
                        f"{prefix}: Invalid answer option label."
                    )

                if not isinstance(description, str) or not description.strip():
                    errors.append(
                        f"{prefix}: Empty answer option description."
                    )

        gold_answer = task.get("gold_answer")

        if not options or gold_answer not in options:
            errors.append(
                f"{prefix}: Reference answer does not match an option."
            )

        if not task.get("evaluator_rationale"):
            errors.append(
                f"{prefix}: Missing evaluator rationale."
            )

        evidence = task.get("evidence")

        if not isinstance(evidence, list) or not evidence:
            errors.append(
                f"{prefix}: Evidence list cannot be empty."
            )
            continue

        evidence_ids = []

        for item in evidence:

            if not isinstance(item, dict):
                errors.append(
                    f"{prefix}: Evidence item must be an object."
                )
                continue

            evidence_id = item.get("id")

            if not evidence_id:
                errors.append(
                    f"{prefix}: Evidence item missing ID."
                )
            else:
                evidence_ids.append(evidence_id)

            if not item.get("text"):
                errors.append(
                    f"{prefix}: Evidence item missing text."
                )

        if len(evidence_ids) != len(set(evidence_ids)):
            errors.append(
                f"{prefix}: Duplicate evidence IDs."
            )

    if len(task_ids) != len(set(task_ids)):
        errors.append("Benchmark contains duplicate task IDs.")

    missing_categories = REQUIRED_CATEGORIES - set(category_counts)

    if missing_categories:
        errors.append(
            f"Missing benchmark categories: "
            f"{sorted(missing_categories)}"
        )

    if errors:
        raise ValueError(
            "Benchmark validation failed:\n- "
            + "\n- ".join(errors)
        )

    return {
        "benchmark_id": benchmark["benchmark_id"],
        "total_tasks": len(tasks),
        "unique_task_ids": len(task_ids) == len(set(task_ids)),
        "category_counts": category_counts,
        "validation_status": "passed",
    }


def validate_benchmark_file(file_path: str) -> dict:

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Benchmark file not found: {file_path}"
        )

    with path.open("r", encoding="utf-8") as file:
        benchmark = json.load(file)

    return validate_benchmark(benchmark)
