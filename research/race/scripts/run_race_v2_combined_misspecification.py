"""Run and persist the exact RACE v2 M6.4 factorial misspecification study.

From the repository root:
    python research/race/scripts/run_race_v2_combined_misspecification.py
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.combined_misspecification import run_combined_misspecification


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root", type=Path,
        default=REPOSITORY_ROOT / "research" / "race" / "outputs",
    )
    args = parser.parse_args()
    result = run_combined_misspecification()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = args.output_root / f"race_v2_combined_misspecification_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    output_path = run_dir / "combined_misspecification.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    print("RACE v2 M6.4 combined recovery-model misspecification")
    print(f"Scenarios: {result['summary']['scenario_count']}")
    print(f"Plan evaluations: {result['methodology']['plan_evaluations']}")
    print("\nBy method:")
    for method, metrics in result["summary"]["by_method"].items():
        print(
            f"  {method}: disagreements={metrics['decision_disagreement_count']}, "
            f"false_feasible={metrics['false_feasible_count']}, "
            f"false_infeasible={metrics['false_infeasible_count']}, "
            f"paired={metrics['paired_reference_feasible_count']}, "
            f"mean_regret={metrics['mean_cost_regret_vs_oracle']}"
        )
    print("\nJoint cost interaction (all methods reference-feasible only):")
    print(
        f"  n={result['summary']['all_methods_reference_feasible_count']}, "
        f"mean={result['summary']['mean_joint_cost_interaction']}, "
        f"min={result['summary']['minimum_joint_cost_interaction']}, "
        f"max={result['summary']['maximum_joint_cost_interaction']}"
    )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
