"""SQLite-backed artifact registry and cycle-safe dependency graph."""
from __future__ import annotations

import json
import sqlite3
import threading
from collections import deque
from pathlib import Path

from .models import Artifact, DependencyRef, DependencyType


class MissingArtifactError(KeyError):
    """Raised when an artifact or dependency endpoint is absent."""


class DependencyCycleError(ValueError):
    """Raised when an edge would introduce a dependency cycle."""


class ArtifactRegistry:
    """Persistent metadata registry.

    Edge orientation is dependent -> prerequisite. If B consumes A, the graph
    stores B -> A. Descendant queries return artifacts that may be affected when
    an upstream artifact changes. Reachability is not a semantic-invalidity claim.
    """

    def __init__(self, database_path: str | Path = ":memory:") -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self.database_path, timeout=30.0, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._initialize()

    def _initialize(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    execution_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS dependencies (
                    child_id TEXT NOT NULL,
                    parent_id TEXT NOT NULL,
                    dependency_type TEXT NOT NULL,
                    PRIMARY KEY (child_id, parent_id),
                    FOREIGN KEY (child_id) REFERENCES artifacts(artifact_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (parent_id) REFERENCES artifacts(artifact_id)
                        ON DELETE RESTRICT,
                    CHECK (child_id <> parent_id)
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_dependencies_parent "
                "ON dependencies(parent_id)"
            )

    def register(self, artifact: Artifact) -> Artifact:
        """Insert an artifact and its declared dependencies atomically."""
        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT 1 FROM artifacts WHERE artifact_id = ?",
                (artifact.artifact_id,),
            ).fetchone()
            if existing:
                raise ValueError(f"Artifact already exists: {artifact.artifact_id}")

            for dependency in artifact.dependencies:
                found = self._conn.execute(
                    "SELECT 1 FROM artifacts WHERE artifact_id = ?",
                    (dependency.artifact_id,),
                ).fetchone()
                if not found:
                    raise MissingArtifactError(dependency.artifact_id)
                if self._reachable(
                    start=dependency.artifact_id, target=artifact.artifact_id
                ):
                    raise DependencyCycleError(
                        f"Registering {artifact.artifact_id} would create a cycle."
                    )

            payload = artifact.model_dump(mode="json")
            self._conn.execute(
                "INSERT INTO artifacts(artifact_id, task_id, execution_id, payload_json) "
                "VALUES (?, ?, ?, ?)",
                (
                    artifact.artifact_id,
                    artifact.task_id,
                    artifact.execution_id,
                    json.dumps(payload, sort_keys=True),
                ),
            )
            self._conn.executemany(
                "INSERT INTO dependencies(child_id, parent_id, dependency_type) "
                "VALUES (?, ?, ?)",
                [
                    (artifact.artifact_id, dep.artifact_id, dep.dependency_type.value)
                    for dep in artifact.dependencies
                ],
            )
        return artifact

    def get(self, artifact_id: str) -> Artifact:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM artifacts WHERE artifact_id = ?",
                (artifact_id,),
            ).fetchone()
        if row is None:
            raise MissingArtifactError(artifact_id)
        return Artifact.model_validate_json(row["payload_json"])

    def list_artifacts(
        self, *, task_id: str | None = None, execution_id: str | None = None
    ) -> list[Artifact]:
        clauses: list[str] = []
        params: list[str] = []
        if task_id is not None:
            clauses.append("task_id = ?")
            params.append(task_id)
        if execution_id is not None:
            clauses.append("execution_id = ?")
            params.append(execution_id)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT payload_json FROM artifacts{where} ORDER BY artifact_id",
                params,
            ).fetchall()
        return [Artifact.model_validate_json(row["payload_json"]) for row in rows]

    def add_dependency(
        self, child_id: str, parent_id: str, dependency_type: DependencyType
    ) -> None:
        """Add child -> prerequisite edge, validating endpoints and acyclicity."""
        if child_id == parent_id:
            raise DependencyCycleError("An artifact cannot depend on itself.")
        with self._lock, self._conn:
            records: dict[str, sqlite3.Row] = {}
            for artifact_id in (child_id, parent_id):
                row = self._conn.execute(
                    "SELECT payload_json FROM artifacts WHERE artifact_id = ?",
                    (artifact_id,),
                ).fetchone()
                if row is None:
                    raise MissingArtifactError(artifact_id)
                records[artifact_id] = row

            existing = self._conn.execute(
                "SELECT dependency_type FROM dependencies "
                "WHERE child_id = ? AND parent_id = ?",
                (child_id, parent_id),
            ).fetchone()
            if existing:
                if existing["dependency_type"] != dependency_type.value:
                    raise ValueError(
                        "A dependency pair already exists with a different type."
                    )
                return

            # Adding child -> parent is cyclic if parent already reaches child.
            if self._reachable(start=parent_id, target=child_id):
                raise DependencyCycleError(
                    f"Adding {child_id} -> {parent_id} would create a cycle."
                )

            self._conn.execute(
                "INSERT INTO dependencies(child_id, parent_id, dependency_type) "
                "VALUES (?, ?, ?)",
                (child_id, parent_id, dependency_type.value),
            )
            child = Artifact.model_validate_json(records[child_id]["payload_json"])
            updated = child.model_copy(
                update={
                    "dependencies": [
                        *child.dependencies,
                        DependencyRef(
                            artifact_id=parent_id,
                            dependency_type=dependency_type,
                        ),
                    ]
                }
            )
            self._conn.execute(
                "UPDATE artifacts SET payload_json = ? WHERE artifact_id = ?",
                (updated.model_dump_json(), child_id),
            )

    def _reachable(self, *, start: str, target: str) -> bool:
        pending = [start]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current == target:
                return True
            if current in visited:
                continue
            visited.add(current)
            rows = self._conn.execute(
                "SELECT parent_id FROM dependencies WHERE child_id = ?",
                (current,),
            ).fetchall()
            pending.extend(row["parent_id"] for row in rows)
        return False

    def dependencies_of(self, artifact_id: str) -> list[DependencyRef]:
        artifact = self.get(artifact_id)
        return artifact.dependencies

    def descendants_of(self, artifact_id: str) -> list[str]:
        """Return transitive dependents, nearest first using breadth-first search."""
        self.get(artifact_id)
        with self._lock:
            result: list[str] = []
            seen = {artifact_id}
            queue = deque([artifact_id])
            while queue:
                current = queue.popleft()
                rows = self._conn.execute(
                    "SELECT child_id FROM dependencies WHERE parent_id = ? "
                    "ORDER BY child_id",
                    (current,),
                ).fetchall()
                for row in rows:
                    child = row["child_id"]
                    if child not in seen:
                        seen.add(child)
                        result.append(child)
                        queue.append(child)
        return result

    def dependency_edges(self) -> list[tuple[str, str, str]]:
        """Return (dependent, prerequisite, dependency_type) triples."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT child_id, parent_id, dependency_type FROM dependencies "
                "ORDER BY child_id, parent_id"
            ).fetchall()
        return [
            (row["child_id"], row["parent_id"], row["dependency_type"])
            for row in rows
        ]

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "ArtifactRegistry":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
