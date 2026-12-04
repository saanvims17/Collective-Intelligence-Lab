"""Aggregate-only inspection of MuSiQue decomposition/hop-count metadata.

Gold-side decomposition is used only to characterize the dataset and plan
stratified sampling. This script never prints questions, IDs, decomposition
contents, answers, passages, or support labels.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics


def inspect_hop_distribution(path: str | Path, limit: int | None = None) -> dict:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {source}")
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1 when provided.")

    counts = Counter()
    records_seen = 0
    blank_lines = 0
    malformed_json = 0
    non_object_records = 0
    missing_or_invalid_decomposition = 0
    valid_decomposition_records = 0
    physical_lines = 0

    with source.open("r", encoding="utf-8") as handle:
        for line in handle:
            physical_lines += 1
            if not line.strip():
                blank_lines += 1
                continue
            if limit is not None and records_seen >= limit:
                break
            records_seen += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                malformed_json += 1
                continue
            if not isinstance(record, dict):
                non_object_records += 1
                continue
            decomposition = record.get("question_decomposition")
            if not isinstance(decomposition, list) or not decomposition:
                missing_or_invalid_decomposition += 1
                continue
            # Each decomposition element represents one composed single-hop step.
            # Do not inspect or print any element content.
            valid_decomposition_records += 1
            counts[len(decomposition)] += 1

    total = sum(counts.values())
    distribution = [
        {"hop_count": hops, "records": counts[hops], "proportion": counts[hops] / total}
        for hops in sorted(counts)
    ]
    return {
        "physical_lines_read": physical_lines,
        "records_seen": records_seen,
        "blank_lines_seen": blank_lines,
        "malformed_json_records": malformed_json,
        "non_object_records": non_object_records,
        "missing_or_invalid_decomposition": missing_or_invalid_decomposition,
        "valid_decomposition_records": valid_decomposition_records,
        "hop_count_distribution": distribution,
        "min_hops": min(counts) if counts else None,
        "median_hops": statistics.median(
            [hops for hops, count in counts.items() for _ in range(count)]
        ) if counts else None,
        "max_hops": max(counts) if counts else None,
        "limited": limit is not None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print aggregate MuSiQue hop-count statistics only."
    )
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1.")
    result = inspect_hop_distribution(args.jsonl_path, args.limit)
    print("MuSiQue hop-count inspection (aggregate counts only)")
    print(f"Records seen: {result['records_seen']}")
    print(f"Malformed JSON records: {result['malformed_json_records']}")
    print(f"Non-object records: {result['non_object_records']}")
    print(
        "Missing/invalid decomposition: "
        f"{result['missing_or_invalid_decomposition']}"
    )
    print(f"Valid decomposition records: {result['valid_decomposition_records']}")
    if result["limited"]:
        print("WARNING: LIMITED INSPECTION; not the full split.")
    if result["hop_count_distribution"]:
        print("Hop-count distribution:")
        for item in result["hop_count_distribution"]:
            print(
                f"  {item['hop_count']} hops: {item['records']} "
                f"({item['proportion']:.1%})"
            )
        print(
            f"Hop-count range: min={result['min_hops']} "
            f"median={result['median_hops']} max={result['max_hops']}"
        )
    print("No task IDs, questions, decomposition contents, answers, passages, or labels were printed.")


if __name__ == "__main__":
    main()
