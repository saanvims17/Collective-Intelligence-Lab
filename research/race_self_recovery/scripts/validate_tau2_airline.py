"""Offline smoke test against the real τ-bench English-airline environment.

Requires τ-bench 2.0 installed in the active Python environment.
This script constructs environments and inspects DB hashes only: it does not
create an agent, user simulator, tool call, or model request.
"""
from __future__ import annotations

import argparse
import json

from tau2.domains.airline.environment import get_tasks

from race_recovery.tau_bench_environment import (
    build_tau2_airline_environment_factory,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-id", default="0")
    args = parser.parse_args()

    tasks = get_tasks(task_split_name=None)
    task = next((item for item in tasks if item.id == args.task_id), None)
    if task is None:
        raise SystemExit(f"Airline task ID not found: {args.task_id}")

    factory = build_tau2_airline_environment_factory()
    first = factory.create(task, replicate=0)
    second = factory.create(task, replicate=1)

    if first.environment is second.environment:
        raise SystemExit("FAIL: environment constructor reused an instance.")
    if not first.verify_initial_state() or not second.verify_initial_state():
        raise SystemExit("FAIL: initialized environment hash is not stable.")
    if first.initial_agent_db_hash != second.initial_agent_db_hash:
        raise SystemExit("FAIL: fresh environments have different initial agent DB hashes.")
    if first.initial_user_db_hash is not None or second.initial_user_db_hash is not None:
        raise SystemExit("FAIL: airline environment unexpectedly exposes user DB state.")

    print("TAU2_AIRLINE_ENVIRONMENT_SMOKE_OK")
    print(json.dumps({
        "task_id": task.id,
        "replicates": 2,
        "distinct_environment_instances": True,
        "initial_agent_db_hash": first.initial_agent_db_hash,
        "initial_user_db_hash": first.initial_user_db_hash,
        "initial_state_present": task.initial_state is not None,
        "model_calls": 0,
        "tool_calls": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
