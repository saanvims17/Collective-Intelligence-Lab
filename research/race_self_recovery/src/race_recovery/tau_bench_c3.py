"""Independent C3 native τ-bench orchestrator.

This adapter preserves τ-bench's native Orchestrator lifecycle while keeping
C3 persistence and decision-making separate from the RACE journal/policy.
Only ambiguous assistant cancellation responses invoke the independent
read-only verifier. Mutation calls are never replayed.
"""
from __future__ import annotations

import hashlib
import uuid
from typing import Any

from .condition_controllers import (
    DispatchVerification,
    IndependentVerificationController,
)
from .models import (
    ExecutionState,
    FailureCategory,
    FailureDiagnosis,
    RecoveryAction,
)
from .tau_bench_reconciliation import (
    BenchmarkToolBudget,
    BenchmarkToolBudgetError,
    PostconditionStatus,
    TauBenchReconciliationObserver,
    assess_tool_outcome if False else BenchmarkToolBudget,
)
