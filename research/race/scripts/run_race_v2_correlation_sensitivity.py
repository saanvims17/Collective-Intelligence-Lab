"""Run the exact RACE v2 correlation-sensitivity grid and persist JSON output."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.v2.correlation_sensitivity import (
    DEFAULT_COMPLETENESS_TARGETS,
    DEFAULT_JOINT_VALIDITY_VALUES,
    run_correlation_sensitivity,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root", type=Path,
        default=REPOSITORY_ROOT / "research" / "race" / "outputs",
    )
    parser.add_argument("--marginal-a", type=float, default=0.90)
    parser.add_argument("--marginal-b", type=float, default=0.90)
    parser.add_argument(
        "--joint-values", type=float, nargs="+",
        help="Optional explicit P(A=1,B=1) grid; default is 0.80 through 0.90.",
    )
    parser.add_argument(
        "--completeness-targets", type=float, nargs="+",
        help="Optional explicit all-artifact reliability targets; default is 0.80 through 0.95.",
    )
    args = parser.parse_args()

    result = run_correlation_sensitivity(
        marginal_a=args.marginal_a,
        marginal_b=args.marginal_b,
        joint_validity_values=(
            args.joint_values if args.joint_values is not None
            else DEFAULT_JOINT_VALIDITY_VALUES
        ),
        completeness_targets=(
            args.completeness_targets if args.completeness_targets is not None
            else DEFAULT_COMPLETENESS_TARGETS
        ),
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir = args.output_root / f"race_v2_correlation_sensitivity_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "correlation_sensitivity.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = result["summary"]
    print("RACE v2 correlation sensitivity")
    print(f"Scenarios: {summary['scenario_count']}")
    print(f"Decision disagreements: {summary['decision_disagreement_count']}")
    print(f"Independent false feasible: {summary['independent_false_feasible_count']}")
    print(f"Independent false infeasible: {summary['independent_false_infeasible_count']}")
    print("Results:", output_dir.resolve())


if __name__ == "__main__":
    main()
