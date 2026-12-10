"""Run and persist the exact RACE v2 M6.5-D factorial experiment.

From the repository root:
    python research/race/scripts/run_race_v2_m65_robust_parameter_experiment.py
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.robust_parameter_experiment import run_robust_parameter_experiment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root", type=Path,
        default=REPOSITORY_ROOT / "research" / "race" / "outputs",
    )
    args = parser.parse_args()
    result = run_robust_parameter_experiment()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = args.output_root / f"race_v2_m65_robust_parameter_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    artifacts = {
        "raw_results.json": {
            "methodology": result["methodology"],
            "results": result["results"],
        },
        "scenario_manifest.json": result["scenario_manifest"],
        "summary.json": result["summary"],
    }
    for filename, payload in artifacts.items():
        (run_dir / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )

    print("RACE v2 M6.5-D robust-versus-nominal experiment")
    print(f"Scenarios: {result['summary']['scenario_count']}")
    print(f"Plan evaluations: {result['methodology']['plan_evaluations']}")
    print(f"Robust vertex evaluations: {result['methodology']['robust_vertex_evaluations']}")
    print("\nBy method:")
    for method, metrics in result["summary"]["by_method"].items():
        print(
            f"  {method}: disagreement={metrics['decision_disagreement_count']}, "
            f"false_feasible={metrics['false_feasible_count']}, "
            f"false_infeasible={metrics['false_infeasible_count']}, "
            f"paired={metrics['paired_reference_feasible_count']}, "
            f"mean_regret={metrics['mean_cost_regret_vs_oracle']}"
        )
    coverage = result["summary"]["ambiguity_coverage"]
    robust = result["summary"]["robust_conditional_diagnostics"]
    print(
        f"\nTrue-parameter ambiguity coverage: {coverage['covered_scenario_count']}/"
        f"{(coverage['covered_scenario_count'] + coverage['uncovered_scenario_count'])}"
    )
    print(
        "Robust false-feasible when covered: "
        f"{robust['false_feasible_when_covered_count']}/"
        f"{robust['covered_scenario_count']}"
    )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
