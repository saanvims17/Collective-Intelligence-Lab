"""Fresh-instance τ-bench environment construction and state verification.

A reset is implemented by constructing a new native environment and applying
the task's initial state exactly once. This deliberately avoids calling
Environment.set_state repeatedly on a mutated instance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
from weakref import WeakSet


class TauBenchStateError(RuntimeError):
    """Raised when a fresh benchmark environment cannot be verified."""


@dataclass(frozen=True)
class TauBenchEnvironmentInstance:
    """One isolated environment instance and its initial database fingerprints."""

    task_id: str
    environment: Any
    initial_agent_db_hash: str | None
    initial_user_db_hash: str | None

    def verify_initial_state(self) -> bool:
        """Return whether both database hashes still match the fresh baseline."""
        current_agent = self.environment.get_db_hash()
        current_user = self.environment.get_user_db_hash()
        return (
            current_agent == self.initial_agent_db_hash
            and current_user == self.initial_user_db_hash
        )


class TauBenchFreshEnvironmentFactory:
    """Construct isolated τ-bench environments from immutable task initial state.

    The constructor must be the domain's normal τ-bench environment constructor.
    A new object is created for every call; no environment instance is cached.
    """

    def __init__(
        self,
        environment_constructor: Callable[..., Any],
        *,
        domain: str,
        env_kwargs: dict | None = None,
        solo_mode: bool = False,
        journal: Any | None = None,
    ):
        if not callable(environment_constructor):
            raise TypeError("environment_constructor must be callable.")
        self._constructor = environment_constructor
        self.domain = domain
        self.env_kwargs = dict(env_kwargs or {})
        self.solo_mode = solo_mode
        self.journal = journal
        self._issued_environments: WeakSet[Any] = WeakSet()

    def create(self, task: Any, *, replicate: int) -> TauBenchEnvironmentInstance:
        """Create and initialize one fresh environment for a task replicate."""
        task_id = getattr(task, "id", None)
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("τ-bench task must have a non-empty id.")
        if not isinstance(replicate, int) or replicate < 0:
            raise ValueError("replicate must be a non-negative integer.")

        environment = self._constructor(
            solo_mode=self.solo_mode,
            **dict(self.env_kwargs),
        )
        if environment in self._issued_environments:
            raise TauBenchStateError(
                "Environment constructor reused an object; isolated replicates "
                "require a genuinely fresh environment instance."
            )
        # Weak references detect singleton reuse without retaining every DB in memory.
        try:
            self._issued_environments.add(environment)
        except TypeError as exc:
            raise TauBenchStateError(
                "Environment instances must support weak references and identity hashing."
            ) from exc

        initial_state = getattr(task, "initial_state", None)
        initialization_data = getattr(initial_state, "initialization_data", None)
        initialization_actions = getattr(initial_state, "initialization_actions", None)
        message_history = getattr(initial_state, "message_history", None) or []

        if initialization_data is not None:
            if (
                getattr(initialization_data, "agent_data", None) is not None
                and getattr(environment, "tools", None) is None
            ):
                raise TauBenchStateError(
                    "Task supplies agent initialization data but the environment "
                    "has no agent toolkit."
                )
            if (
                getattr(initialization_data, "user_data", None) is not None
                and hasattr(environment, "user_tools")
                and environment.user_tools is None
            ):
                raise TauBenchStateError(
                    "Task supplies user initialization data but the environment "
                    "has no user toolkit."
                )

        if self.journal is not None:
            self.journal.append("benchmark_environment_initialization_started", {
                "domain": self.domain,
                "replicate": replicate,
                "initialization_action_count": len(initialization_actions or []),
                "initial_message_count": len(message_history),
                "has_initialization_data": initialization_data is not None,
            })

        try:
            environment.set_state(
                initialization_data=initialization_data,
                initialization_actions=initialization_actions,
                message_history=list(message_history),
                strict=True,
            )
            agent_hash = environment.get_db_hash()
            user_hash = environment.get_user_db_hash()
        except Exception as exc:
            if self.journal is not None:
                self.journal.append("benchmark_environment_initialization_failed", {
                    "domain": self.domain,
                    "replicate": replicate,
                    "error_type": type(exc).__name__,
                })
            raise

        instance = TauBenchEnvironmentInstance(
            task_id=task_id,
            environment=environment,
            initial_agent_db_hash=agent_hash,
            initial_user_db_hash=user_hash,
        )
        if not instance.verify_initial_state():
            raise TauBenchStateError(
                "Fresh environment database hashes changed immediately after "
                "initialization; refusing to start the replicate."
            )

        if self.journal is not None:
            self.journal.append("benchmark_environment_initialized", {
                "domain": self.domain,
                "replicate": replicate,
                "agent_db_sha256": agent_hash,
                "user_db_sha256": user_hash,
            })
        return instance

    def restore(self, task: Any, *, replicate: int) -> TauBenchEnvironmentInstance:
        """Recover by creating a new environment and replaying initial state.

        This is a new instance, not an in-place rollback. The old environment
        is intentionally left untouched for forensic inspection.
        """
        if self.journal is not None:
            self.journal.append("benchmark_environment_fresh_restore_requested", {
                "domain": self.domain,
                "replicate": replicate,
            })
        return self.create(task, replicate=replicate)


def verify_tau2_environment_unchanged(
    instance: TauBenchEnvironmentInstance,
    *,
    journal: Any | None = None,
) -> bool:
    """Check current DB hashes against the instance's initialization baseline."""
    unchanged = instance.verify_initial_state()
    if journal is not None:
        journal.append("benchmark_environment_state_verified", {
            "task_id": instance.task_id,
            "unchanged_from_initial": unchanged,
        })
    return unchanged



def build_tau2_airline_environment_factory(*, journal: Any | None = None):
    """Build the candidate English-airline factory using τ-bench's native constructor.

    Import is lazy so the core RACE package remains usable without τ-bench.
    The returned factory creates a new FlightDB-backed Environment per call.
    """
    try:
        from tau2.domains.airline.environment import get_environment
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package to use "
            "the native airline environment."
        ) from exc

    return TauBenchFreshEnvironmentFactory(
        get_environment,
        domain="airline",
        solo_mode=False,
        journal=journal,
    )
