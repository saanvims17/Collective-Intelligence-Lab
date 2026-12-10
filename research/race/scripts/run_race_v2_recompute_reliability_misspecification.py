"""Run and persist the exact M6.3-A recomputation misspecification study.

From the repository root:
    python research/race/scripts/run_race_v2_recompute_reliability_misspecification.py
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.recompute_reliability_misspecification import (
    run_recompute_reliability_misspecification,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=REPOSITORY_ROOT / "research" / "race" / "outputs",
    )
    args = parser.parse_args()

    result = run_recompute_reliability_misspecification()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = args.output_root / f"race_v2_recompute_reliability_misspecification_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    output_path = run_dir / "recompute_reliability_misspecification.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]
    print("RACE v2 M6.3-A recomputation reliability misspecification")
    print(f"Scenarios: {summary['scenario_count']}")
    print(f"Decision disagreements: {summary['decision_disagreement_count']}")
    print(f"Nominal false feasible: {summary['nominal_false_feasible_count']}")
    print(f"Nominal false infeasible: {summary['nominal_false_infeasible_count']}")
    print(f"Paired reference-feasible: {summary['paired_reference_feasible_count']}")
    print(f"Mean cost regret vs oracle: {summary['mean_cost_regret_vs_oracle']}")
    print(f"Maximum cost regret vs oracle: {summary['maximum_cost_regret_vs_oracle']}")
    print("\nBy logit shift:")
    for shift, metrics in result["by_logit_shift"].items():
        print(
            f"  {shift}: disagreements={metrics['decision_disagreement_count']}, "
            f"false_feasible={metrics['nominal_false_feasible_count']}, "
            f"false_infeasible={metrics['nominal_false_infeasible_count']}, "
            f"mean_regret={metrics['mean_cost_regret_vs_oracle']}"
        )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
