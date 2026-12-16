"""
Picard Weather - Analytical Snapshot and Cache

Role
----
Provide thread-safe publication and retrieval of the
latest successfully completed analytical workload.

Responsibilities
----------------
- Define the immutable analytical snapshot contract.
- Assign sequential snapshot generation identifiers.
- Publish completed analytical snapshots atomically.
- Provide concurrent access to the current snapshot.
- Preserve the previous snapshot until replacement.

Scope Boundaries
----------------
This module does not execute analytical algorithms,
retrieve observations, schedule refreshes, perform
failure recovery or expose public API endpoints.

Requirements
------------
- Prevent exposure of partially published snapshots.
- Support concurrent readers and a publishing process.
- Preserve analytical evaluation and generation timestamps.
- Retain unavailable analytical results within snapshots.
- Distinguish an uninitialized cache from a completed
  analytical snapshot.
- Preserve the current snapshot when publication fails.

Semantics
---------
A snapshot represents one successfully completed
analytical workload.

Evaluation time represents the common end boundary
of the analytical windows.

Generation time represents completion of analytical
processing.

Generation identifiers increase sequentially for each
successful publication.

Generation identifiers are local to the cache lifetime
and restart when the application process restarts.

A completed snapshot may contain unavailable individual
analytical results.

Snapshot completeness refers to successful workload
execution rather than validity of every analytical value.

An empty cache indicates that no snapshot has yet been
successfully published.

Constraints
-----------
Snapshot timestamps must be timezone-aware.

All analytical results must share the snapshot
evaluation timestamp as their window end.

Generation time must not precede evaluation time.

Execution duration must be finite and nonnegative.

Snapshots must contain unique analytical result identities.

Design Decisions
----------------
Immutable dataclasses and tuples are used to prevent
unintended changes to published results.

A threading lock protects publication and retrieval of
the current snapshot reference.

Readers receive the immutable snapshot reference rather
than a copied collection.

Only successful publication increments the generation.

POC Limitations
---------------
Only the latest successful snapshot is retained.

The cache is process-local and nonpersistent.

No historical analytical snapshots are retained.

Workload completeness relative to configuration remains
the responsibility of the orchestrator.

Refresh failure information and scheduling state are
managed separately by the periodic analysis service.

Multiple application worker processes would maintain
independent caches.

Migration Considerations
------------------------
Formal implementation may introduce persistent or shared
analytical result storage.

Future contracts may require configuration version,
algorithm provenance, workload identity and quality
metadata.

Cache publication semantics should remain consistent
when analytical results migrate to external storage.
"""

import math

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock

from analysis_models import AnalysisResult


@dataclass(frozen=True, slots=True)
class AnalysisSnapshot:
    """Represent one immutable analytical workload generation."""

    generation: int
    evaluation_time: datetime
    generated_at: datetime
    execution_duration_seconds: float
    results: tuple[AnalysisResult, ...]


class AnalysisCache:
    """Maintain the latest successfully published snapshot."""

    def __init__(self):

        self._lock = Lock()
        self._snapshot: AnalysisSnapshot | None = None

    def get(self) -> AnalysisSnapshot | None:
        """
        Return the current immutable snapshot.

        None indicates that no successful publication
        has occurred.
        """

        with self._lock:
            return self._snapshot

    def publish(
        self,
        *,
        evaluation_time: datetime,
        generated_at: datetime,
        execution_duration_seconds: float,
        results: Sequence[AnalysisResult],
    ) -> AnalysisSnapshot:
        """
        Validate and atomically publish a completed workload.

        Validation occurs before replacing the current
        snapshot. Failed validation leaves the previous
        snapshot and generation unchanged.
        """

        if (
            evaluation_time.utcoffset() is None
            or generated_at.utcoffset() is None
        ):
            raise ValueError(
                "Snapshot timestamps must be timezone-aware"
            )

        evaluation_time = evaluation_time.astimezone(
            timezone.utc
        )

        generated_at = generated_at.astimezone(
            timezone.utc
        )

        if generated_at < evaluation_time:
            raise ValueError(
                "Generation time precedes evaluation time"
            )

        if (
            not math.isfinite(execution_duration_seconds)
            or execution_duration_seconds < 0
        ):
            raise ValueError(
                "Execution duration must be finite "
                "and nonnegative"
            )

        immutable_results = tuple(results)

        if not immutable_results:
            raise ValueError(
                "Analytical snapshot cannot be empty"
            )

        if any(
            result.window_end != evaluation_time
            for result in immutable_results
        ):
            raise ValueError(
                "Inconsistent analytical evaluation boundaries"
            )

        identities = {
            (
                result.sensor_id,
                result.measurement_id,
                result.analysis_id,
                result.window_start,
                result.window_end,
            )
            for result in immutable_results
        }

        if len(identities) != len(immutable_results):
            raise ValueError(
                "Duplicate analytical result identities"
            )

        # Validation is completed before acquiring the
        # publication lock, minimizing reader contention.

        with self._lock:

            generation = (
                1
                if self._snapshot is None
                else self._snapshot.generation + 1
            )

            snapshot = AnalysisSnapshot(
                generation=generation,
                evaluation_time=evaluation_time,
                generated_at=generated_at,
                execution_duration_seconds=(
                    execution_duration_seconds
                ),
                results=immutable_results,
            )

            self._snapshot = snapshot

            return snapshot
