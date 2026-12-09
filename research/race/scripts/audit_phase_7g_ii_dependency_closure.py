"""Audit objective scopes against the declared semantic dependency graph.

Run from the repository root:
    python research/race/scripts/audit_phase_7g_ii_dependency_closure.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.experiments.dependency_closure import backward_dependency_closure
from race.experiments.objective_scope import (
    CRITICAL_SCOPE_ARTIFACTS,
    FULL_RESTORATION_ARTIFACTS,
    OBJECTIVE_SCOPE_CONFIGS,
    TASK_ONLY_ARTIFACTS,
)
from race.recovery.strategies import SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS


def build_report() -> dict[str, object]:
    known = FULL_RESTORATION_ARTIFACTS
    closure = backward_dependency_closure(
        ("final_result",),
        SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
        known,
    )
    closure_list = sorted(closure)
    scope_checks = {}
    for scope_id, artifact_ids in OBJECTIVE_SCOPE_CONFIGS.items():
        selected = set(artifact_ids)
        scope_checks[scope_id] = {
            "artifact_count": len(selected),
            "matches_final_result_ancestor_closure": selected == set(closure),
            "missing_from_scope": sorted(set(closure) - selected),
            "outside_ancestor_closure": sorted(selected - set(closure)),
        }

    return {
        "phase": "7G-II-A",
        "analysis_type": "declared_semantic_dependency_closure",
        "target_artifact_ids": ["final_result"],
        "known_artifact_ids": sorted(known),
        "semantic_dependency_edges": [
            {"prerequisite": parent, "dependent": child}
            for parent, child in SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS
        ],
        "semantic_ancestor_closure": closure_list,
        "semantic_ancestor_closure_count": len(closure_list),
        "artifacts_outside_target_ancestor_closure": sorted(set(known) - set(closure)),
        "critical_scope_exactly_matches_ancestor_closure": (
            set(CRITICAL_SCOPE_ARTIFACTS) == set(closure)
        ),
        "scope_checks": scope_checks,
        "interpretation_limits": [
            "This report audits the declared graph, not empirically learned dependencies.",
            "A graph ancestor is a declared semantic prerequisite, not proof of operational necessity in every execution.",
            "The graph omits execution_state as a semantic prerequisite of final_result.",
            "The audit does not establish why two optimizer conditions selected identical plans; reliability feasibility and action costs must also be examined.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = build_report()
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
