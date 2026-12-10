"""Run and persist the exact RACE v2 M6.2 dependence experiment.

From the repository root:
    python research/race/scripts/run_race_v2_dependency_context_sensitivity.py
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.dependency_context_sensitivity import (
    run_dependency_context_sensitivity,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=REPOSITORY_ROOT / "research" / "race" / "outputs",
    )
    args = parser.parse_args()

    result = run_dependency_context_sensitivity()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = args.output_root / f"race_v2_dependency_context_sensitivity_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    output_path = run_dir / "dependency_context_sensitivity.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]
    print("RACE v2 dependency + shared-context sensitivity")
    print(f"Scenarios: {summary['scenario_count']}")
    print(f"Decision disagreements: {summary['decision_disagreement_count']}")
    print(f"Independent false feasible: {summary['independent_false_feasible_count']}")
    print(f"Independent false infeasible: {summary['independent_false_infeasible_count']}")
    print(
        "Paired reference-feasible scenarios: "
        f"{summary['paired_reference_feasible_count']}"
    )
    print(
        "Mean paired cost difference (independent - RACE): "
        f"{summary['mean_paired_cost_difference_independent_minus_race']}"
    )
    print(f"RACE cost savings: {summary['paired_cost_savings_count_for_race']}")
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
