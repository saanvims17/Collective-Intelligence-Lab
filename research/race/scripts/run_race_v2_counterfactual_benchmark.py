"""Run and persist the RACE v2 CF-01 to CF-08 paired benchmark.

From the repository root:
    python research/race/scripts/run_race_v2_counterfactual_benchmark.py
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.counterfactual_benchmark import (
    DEFAULT_MASTER_SEED,
    DEFAULT_SAMPLES_PER_PLAN,
    benchmark_artifacts,
    run_counterfactual_benchmark,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_MASTER_SEED)
    parser.add_argument("--samples-per-plan", type=int, default=DEFAULT_SAMPLES_PER_PLAN)
    parser.add_argument("--output-root", type=Path, default=REPOSITORY_ROOT / "research" / "race" / "outputs")
    args = parser.parse_args()

    if args.samples_per_plan < 1:
        parser.error("--samples-per-plan must be at least 1")

    result = run_counterfactual_benchmark(
        master_seed=args.seed,
        samples_per_plan=args.samples_per_plan,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = args.output_root / f"race_v2_counterfactual_seed{args.seed}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    artifacts = benchmark_artifacts(result)
    for filename, payload in artifacts.items():
        (run_dir / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )

    print(f"Benchmark: {result['manifest']['benchmark']}")
    print(f"Scenarios: {result['manifest']['scenario_count']}")
    print(f"Counterfactual groups: {result['manifest']['independent_group_count']}")
    print(f"Methods: {len(result['manifest']['methods'])}")
    print(f"Scenario-method rows: {len(result['scenario_results'])}")
    print(f"Integrity audit: {'PASSED' if result['integrity_report']['passed'] else 'FAILED'}")
    for method, summary in result["method_summaries"].items():
        print(
            f"{method}: selected={summary['selected_plan_count']} "
            f"reference_feasible={summary['reference_feasible_count']} "
            f"mean_cost={summary['mean_direct_cost']} "
            f"mean_cost_regret={summary['mean_cost_regret']}"
        )
    print(f"Results: {run_dir}")

    if not result["integrity_report"]["passed"]:
        raise SystemExit("Benchmark integrity audit failed: " + "; ".join(result["integrity_report"]["issues"]))


if __name__ == "__main__":
    main()
