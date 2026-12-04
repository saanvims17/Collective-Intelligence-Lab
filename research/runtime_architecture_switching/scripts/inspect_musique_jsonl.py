"""Inspect MuSiQue JSONL structure without exposing gold labels or passage text.

This is a local, offline dataset-inspection utility. It never writes or uploads
dataset contents and deliberately reports structure/lengths rather than values.
"""

import argparse
import json
from collections import Counter
from pathlib import Path


def type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return type(value).__name__


def summarize_value(value):
    result = {"type": type_name(value)}
    if isinstance(value, dict):
        result["keys"] = sorted(value.keys())
    elif isinstance(value, list):
        result["length"] = len(value)
        if value:
            result["item_type"] = type_name(value[0])
            if isinstance(value[0], dict):
                result["first_item_keys"] = sorted(value[0].keys())
    elif isinstance(value, str):
        result["character_length"] = len(value)
    return result


def inspect(path: Path, limit: int):
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(
                    f"Invalid JSON on non-empty line {line_number}: {exc}"
                ) from exc
            if len(records) >= limit:
                break

    if not records:
        raise SystemExit("No JSON records found.")

    print(f"File: {path}")
    print(f"Records inspected: {len(records)}")
    print("\nTop-level key presence and observed types:")
    all_keys = sorted(set().union(*(record.keys() for record in records)))
    for key in all_keys:
        types = Counter(type_name(record.get(key)) for record in records)
        print(f"  {key}: {dict(types)}")

    first = records[0]
    print("\nFirst-record structural summary (values intentionally omitted):")
    for key in sorted(first):
        print(f"  {key}: {summarize_value(first[key])}")

    paragraph_lists = [
        record.get("paragraphs")
        for record in records
        if isinstance(record.get("paragraphs"), list)
    ]
    if paragraph_lists:
        paragraph_counts = [len(items) for items in paragraph_lists]
        print("\nParagraph counts:")
        print(
            f"  min={min(paragraph_counts)} "
            f"median={sorted(paragraph_counts)[len(paragraph_counts)//2]} "
            f"max={max(paragraph_counts)}"
        )
        paragraph_keys = Counter()
        for items in paragraph_lists:
            for paragraph in items:
                if isinstance(paragraph, dict):
                    paragraph_keys.update(paragraph.keys())
        print(f"  observed paragraph keys: {sorted(paragraph_keys)}")

    print("\nSafety note:")
    print("  Gold answers, aliases, support labels, and passage text were not printed.")
    print("  This utility does not infer a TaskData mapping or select experiment items.")


def main():
    parser = argparse.ArgumentParser(
        description="Inspect structure of a MuSiQue JSONL split."
    )
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if not args.jsonl_path.is_file():
        parser.error(f"File does not exist: {args.jsonl_path}")
    inspect(args.jsonl_path, args.limit)


if __name__ == "__main__":
    main()
