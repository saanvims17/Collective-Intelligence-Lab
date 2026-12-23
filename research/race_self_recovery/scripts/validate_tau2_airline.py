"""Offline smoke test against the real tau-bench English-airline environment.

Requires the pinned tau-bench 2.0 package and TAU2_DATA_DIR pointing at the
matching upstream data tree. Constructs environments and inspects tool metadata
and DB hashes only: no agent, user simulator, tool call, or model request.
"""
from __future__ import annotations

import argparse
import json

from tau2.domains.airline.environment import get_tasks

from race_recovery.tau_bench_environment import (
    build_tau2_airline_environment_factory,
)
from race_recovery.tau_bench_safety import (
    RetryDisposition,
    assess_tool_outcome,
)
from race_recovery.tau_bench_reconciliation import (
    StateChange,
    capture_environment_fingerprint,
    compare_environment_fingerprints,
)


def inspect_tool_catalog(environment):
    """Read the native airline toolkit's declared type and mutation metadata."""
    toolkit = environment.tools
    catalog = []
    for name in sorted(toolkit.get_tools()):
        mutates_state = toolkit.tool_mutates_state(name)
        tool_type = toolkit.tool_type(name)
        assessment = assess_tool_outcome(
            mutates_state=mutates_state,
            response_received=False,
            tool_type=tool_type.value,
        )
        if tool_type.value in {"write", "generic"} and assessment.retry_disposition is not RetryDisposition.RECONCILE_BEFORE_RETRY:
            raise SystemExit(f"FAIL: {tool_type.value} tool {name} was not gated for reconciliation.")
        catalog.append({
            "name": name,
            "tool_type": tool_type.value,
            "mutates_state": mutates_state,
            "ambiguous_outcome_disposition": assessment.retry_disposition.value,
        })
    if not catalog:
        raise SystemExit("FAIL: native airline toolkit exposed no tools.")
    return catalog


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

    tool_catalog = inspect_tool_catalog(first.environment)
    mutating_count = sum(item["tool_type"] == "write" for item in tool_catalog)
    read_only_count = sum(item["tool_type"] == "read" for item in tool_catalog)
    generic_count = sum(item["tool_type"] == "generic" for item in tool_catalog)

    pre_fingerprint = capture_environment_fingerprint(first.environment)
    post_fingerprint = capture_environment_fingerprint(first.environment)
    fingerprint_evidence = compare_environment_fingerprints(
        pre_fingerprint, post_fingerprint, tool_type="write"
    )
    if fingerprint_evidence.state_change is not StateChange.UNCHANGED:
        raise SystemExit("FAIL: repeated read-only fingerprint capture did not remain stable.")
    if not fingerprint_evidence.postcondition_verification_required:
        raise SystemExit("FAIL: WRITE postcondition verification was not required.")

    print("TAU2_AIRLINE_ENVIRONMENT_SMOKE_OK")
    print(json.dumps({
        "task_id": task.id,
        "replicates": 2,
        "distinct_environment_instances": True,
        "initial_agent_db_hash": first.initial_agent_db_hash,
        "initial_user_db_hash": first.initial_user_db_hash,
        "initial_state_present": task.initial_state is not None,
        "tool_count": len(tool_catalog),
        "mutating_tool_count": mutating_count,
        "read_tool_count": read_only_count,
        "generic_tool_count": generic_count,
        "fingerprint_capture_available": pre_fingerprint.error_type is None,
        "fingerprint_state_change": fingerprint_evidence.state_change.value,
        "write_postcondition_verification_required": fingerprint_evidence.postcondition_verification_required,
        "tool_catalog": tool_catalog,
        "model_calls": 0,
        "tool_calls": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
