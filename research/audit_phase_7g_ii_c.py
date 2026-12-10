import json
from collections import defaultdict, Counter
from pathlib import Path

path = (
    Path(__file__).resolve().parent
    / "race"
    / "outputs"
    / "phase_7g_ii_c_race-536f8e4d796f6116_20261210T020911_217102Z"
    / "raw_completeness_executions.json"
)

with path.open() as f:
    executions = json.load(f)

print("Total executions:", len(executions))

groups = defaultdict(list)
artifact_actions = defaultdict(Counter)
scenario_types = Counter()

for e in executions:
    key = (
        e["objective_target"],
        e["completeness_target"],
        e["scope_id"],
    )
    groups[key].append(e)

    scenario_types[
        "clean" if e["scenario_id"].endswith("__clean") else "faulted"
    ] += 1

    for artifact, action in e["action_plan"]:
        artifact_actions[(key, artifact)][action] += 1

print("\nSCENARIO TYPES")
print(dict(scenario_types))

print("\nCONFIGURATION AUDIT")
for key, rows in sorted(groups.items()):
    n = len(rows)
    print({
        "objective_target": key[0],
        "completeness_target": key[1],
        "scope": key[2],
        "count": n,
        "feasibility": sum(r["feasible"] for r in rows) / n,
        "objective_success": sum(
            r["realized_objective_success"] for r in rows
        ) / n,
        "all_artifact_success": sum(
            r["realized_all_artifact_success"] for r in rows
        ) / n,
        "mean_cost": sum(r["total_cost"] for r in rows) / n,
        "mean_recomputations": sum(
            r["recomputation_count"] for r in rows
        ) / n,
    })

print("\nARTIFACT ACTION AUDIT")
for key, counts in sorted(artifact_actions.items()):
    print(key, dict(counts))