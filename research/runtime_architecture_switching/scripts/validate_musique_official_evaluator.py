"""Run a synthetic oracle round-trip through the official MuSiQue evaluator.

This is an offline compatibility check, not a model evaluation. It deliberately
uses evaluator-only gold fields to construct perfect synthetic predictions.
Those values are never sent to an agent or an API.
"""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique_predictions import (  # noqa: E402
    MuSiQuePrediction,
    write_musique_predictions,
)


def load_gold_records(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid gold JSONL at line {line_number}.") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Gold record at line {line_number} is not an object.")
            records.append(record)
    if not records:
        raise ValueError("Gold dataset contains no records.")
    return records


def build_oracle_predictions(records: list[dict]) -> list[MuSiQuePrediction]:
    """Create perfect synthetic predictions strictly for evaluator plumbing."""
    predictions = []
    for record in records:
        paragraphs = record.get("paragraphs")
        if not isinstance(paragraphs, list):
            raise ValueError("Gold record has an invalid paragraph list.")
        support_indices = tuple(
            paragraph["idx"]
            for paragraph in paragraphs
            if isinstance(paragraph, dict) and paragraph.get("is_supporting") is True
        )
        answerable = record.get("answerable")
        if not isinstance(answerable, bool):
            raise ValueError("Gold record has an invalid answerability label.")
        answer = record.get("answer")
        if not isinstance(answer, str):
            raise ValueError("Gold record has an invalid answer field.")
        predictions.append(
            MuSiQuePrediction(
                task_id=record.get("id"),
                predicted_answer=answer if answerable else "",
                predicted_support_indices=support_indices,
                predicted_answerable=answerable,
            )
        )
    return predictions


def run_oracle_validation(gold_path: Path, official_repo: Path) -> dict:
    evaluator = official_repo / "evaluate_v1.0.py"
    metrics_dir = official_repo / "metrics"
    if not evaluator.is_file() or not metrics_dir.is_dir():
        raise FileNotFoundError(
            "Official repository must contain evaluate_v1.0.py and metrics/."
        )

    records = load_gold_records(gold_path)
    predictions = build_oracle_predictions(records)
    expected_ids = [record.get("id") for record in records]

    with tempfile.TemporaryDirectory(prefix="musique-oracle-") as temp_dir:
        prediction_path = Path(temp_dir) / "oracle_predictions.jsonl"
        write_musique_predictions(
            predictions,
            prediction_path,
            expected_task_ids=expected_ids,
        )
        completed = subprocess.run(
            [
                sys.executable,
                str(evaluator),
                str(prediction_path),
                str(gold_path),
            ],
            cwd=official_repo,
            capture_output=True,
            text=True,
            check=True,
        )
        try:
            metrics = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "Official evaluator did not return parseable JSON metrics."
            ) from exc

    required_metrics = ("answer_f1", "answer_em", "support_f1")
    for metric_name in required_metrics:
        if metric_name not in metrics or not math.isclose(
            float(metrics[metric_name]), 1.0, abs_tol=1e-9
        ):
            raise AssertionError(
                f"Oracle evaluator check failed for metric: {metric_name}"
            )
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Validate prediction JSONL compatibility with the official evaluator "
            "using synthetic perfect predictions; no model/API calls."
        )
    )
    parser.add_argument("--gold", required=True, type=Path)
    parser.add_argument("--official-repo", required=True, type=Path)
    args = parser.parse_args()
    if not args.gold.is_file():
        parser.error(f"Gold dataset does not exist: {args.gold}")
    if not args.official_repo.is_dir():
        parser.error(f"Official repository directory does not exist: {args.official_repo}")

    metrics = run_oracle_validation(args.gold, args.official_repo)
    print("Synthetic oracle round-trip: PASSED")
    print("This is evaluator plumbing validation, not a model result.")
    print(f"Records checked: {len(load_gold_records(args.gold))}")
    print("Official evaluator metrics:")
    print(json.dumps(metrics, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
