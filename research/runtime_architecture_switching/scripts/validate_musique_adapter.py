"""Validate MuSiQue adapter output without printing task or gold values."""

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique import load_musique_jsonl  # noqa: E402


FORBIDDEN_AGENT_KEYS = {
    "answer",
    "answer_aliases",
    "answerable",
    "is_supporting",
    "question_decomposition",
    "paragraph_support_idx",
}


def _all_mapping_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _all_mapping_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _all_mapping_keys(child)


def validate(path: Path, limit: int) -> None:
    examples = load_musique_jsonl(path, limit=limit)
    total_passages = 0
    answerable_count = 0
    support_counts = []

    for example in examples:
        agent_payload = example.agent_task.model_dump(mode="json")
        serialized = json.dumps(agent_payload, ensure_ascii=False)
        leaked_keys = FORBIDDEN_AGENT_KEYS.intersection(_all_mapping_keys(agent_payload))
        if leaked_keys:
            raise SystemExit(
                f"Agent task {example.task_id} contains forbidden top-level keys: "
                + ", ".join(sorted(leaked_keys))
            )
        if "question_decomposition" in serialized or "paragraph_support_idx" in serialized:
            raise SystemExit(
                f"Agent task {example.task_id} contains decomposition metadata."
            )

        evidence_ids = {item.source_id for item in example.agent_task.evidence}
        evaluator_ids = set(example.evaluation_only.supporting_paragraph_ids)
        if not evaluator_ids.issubset(evidence_ids):
            raise SystemExit(
                f"Evaluator support IDs for {example.task_id} do not map to agent evidence."
            )

        total_passages += len(example.agent_task.evidence)
        answerable_count += int(example.evaluation_only.answerable)
        support_counts.append(len(evaluator_ids))

    print(f"Records validated: {len(examples)}")
    print(f"Candidate passages mapped: {total_passages}")
    print(f"Answerable records (evaluator-only count): {answerable_count}")
    print(
        "Supporting passage labels (evaluator-only): "
        f"min={min(support_counts)} median={sorted(support_counts)[len(support_counts)//2]} "
        f"max={max(support_counts)}"
    )
    print("Agent/evaluator boundary checks: PASSED")
    print("No question text, passage text, gold answers, or gold labels were printed.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate MuSiQue adapter mapping without exposing record contents."
    )
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if not args.jsonl_path.is_file():
        parser.error(f"File does not exist: {args.jsonl_path}")
    validate(args.jsonl_path, args.limit)


if __name__ == "__main__":
    main()
