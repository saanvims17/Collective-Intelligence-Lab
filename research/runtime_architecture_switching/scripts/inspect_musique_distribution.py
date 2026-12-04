"""Stream structural MuSiQue statistics without printing record contents."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique import parse_musique_record  # noqa: E402


def _distribution(values: list[int]) -> dict[str, int | float | None]:
    if not values:
        return {"min": None, "median": None, "p90": None, "max": None, "mean": None}
    ordered = sorted(values)
    p90_index = max(0, min(len(ordered) - 1, math.ceil(0.90 * len(ordered)) - 1))
    return {
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p90": ordered[p90_index],
        "max": ordered[-1],
        "mean": round(statistics.mean(ordered), 2),
    }


def inspect_distribution(path: str | Path) -> dict:
    """Inspect the full JSONL file and return aggregate counts only.

    Malformed JSON and schema-invalid records are counted and skipped so one
    bad line does not hide the rest of the split. Task IDs are used only for
    duplicate detection and are never included in the returned report.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {file_path}")

    physical_lines = 0
    blank_lines = 0
    malformed_json_lines = 0
    invalid_schema_records = 0
    duplicate_task_id_records = 0
    seen_task_ids: set[str] = set()
    valid_records = 0
    answerability = Counter()
    candidate_counts: list[int] = []
    support_counts: list[int] = []

    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            physical_lines += 1
            if not line.strip():
                blank_lines += 1
                continue
            try:
                raw_record = json.loads(line)
            except json.JSONDecodeError:
                malformed_json_lines += 1
                continue

            raw_id = raw_record.get("id") if isinstance(raw_record, dict) else None
            if isinstance(raw_id, str):
                if raw_id in seen_task_ids:
                    duplicate_task_id_records += 1
                else:
                    seen_task_ids.add(raw_id)

            try:
                example = parse_musique_record(raw_record, line_number=line_number)
            except (ValueError, TypeError, KeyError):
                invalid_schema_records += 1
                continue

            valid_records += 1
            answerability["answerable" if example.evaluation_only.answerable else "unanswerable"] += 1
            candidate_counts.append(len(example.agent_task.evidence))
            # Support labels remain evaluator-only; only aggregate counts leave
            # this function, never the identities or record-level labels.
            support_counts.append(len(example.evaluation_only.supporting_paragraph_ids))

    return {
        "physical_lines": physical_lines,
        "blank_lines": blank_lines,
        "malformed_json_lines": malformed_json_lines,
        "invalid_schema_records": invalid_schema_records,
        "valid_records_including_duplicate_ids": valid_records,
        "unique_task_ids_seen": len(seen_task_ids),
        "duplicate_task_id_records": duplicate_task_id_records,
        "answerable_records": answerability["answerable"],
        "unanswerable_records": answerability["unanswerable"],
        "candidate_passages_per_record": _distribution(candidate_counts),
        "supporting_passages_per_record_evaluator_only": _distribution(support_counts),
    }


def format_report(report: dict) -> str:
    """Format only aggregate structural statistics."""
    lines = [
        "MuSiQue structural inspection (aggregate counts only)",
        f"Physical lines: {report['physical_lines']}",
        f"Blank lines: {report['blank_lines']}",
        f"Malformed JSON lines: {report['malformed_json_lines']}",
        f"Schema-invalid records: {report['invalid_schema_records']}",
        f"Valid records (including duplicate IDs): {report['valid_records_including_duplicate_ids']}",
        f"Unique task IDs seen: {report['unique_task_ids_seen']}",
        f"Duplicate task-ID records: {report['duplicate_task_id_records']}",
        f"Answerable records (evaluator-only aggregate): {report['answerable_records']}",
        f"Unanswerable records (evaluator-only aggregate): {report['unanswerable_records']}",
    ]
    for key, title in (
        ("candidate_passages_per_record", "Candidate passages per record"),
        ("supporting_passages_per_record_evaluator_only", "Supporting passages per record (evaluator-only aggregate)"),
    ):
        stats = report[key]
        lines.append(
            f"{title}: min={stats['min']} median={stats['median']} "
            f"p90={stats['p90']} max={stats['max']} mean={stats['mean']}"
        )
    lines.append("No task IDs, questions, passage text, answers, or record-level labels were printed.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect full MuSiQue JSONL structure without exposing record contents."
    )
    parser.add_argument("jsonl_path", type=Path)
    args = parser.parse_args()
    if not args.jsonl_path.is_file():
        parser.error(f"File does not exist: {args.jsonl_path}")
    print(format_report(inspect_distribution(args.jsonl_path)))


if __name__ == "__main__":
    main()
