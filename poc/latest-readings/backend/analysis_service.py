"""
Picard Weather - Periodic Analytical Refresh Service

Role
----
Manage the execution lifecycle of periodic environmental
and sensor reception analytical processing.

Responsibilities
----------------
- Execute an initial analytical refresh.
- Schedule subsequent analytical refreshes.
- Prevent overlapping refresh executions.
- Publish successfully completed analytical snapshots.
- Retain existing snapshots following execution failures.
- Maintain analytical service operational statistics.
- Support orderly startup and shutdown.

Scope Boundaries
----------------
This module does not define analytical workloads,
implement analytical algorithms, retrieve archive data,
define public API schemas or render analytical results.

Requirements
------------
- Execute independently of HTTP requests.
- Support a configurable refresh interval.
- Execute analytical processing outside the HTTP
  asynchronous event loop.
- Publish only successfully completed workloads.
- Continue operation following recoverable refresh failures.
- Preserve the previous successful analytical snapshot
  when a refresh fails.
- Support thread-safe operational state retrieval.
- Support interruptible waiting between refreshes.

Semantics
---------
The first analytical refresh is attempted immediately
after the worker thread starts.

The refresh interval is a fixed delay measured from
completion of one refresh attempt to initiation of
the next attempt.

Refresh execution and snapshot publication constitute
one refresh attempt.

A workload containing unavailable individual analytical
results may still constitute a successful refresh.

A refresh failure indicates an unexpected execution
or publication exception.

Operational counters are cumulative over the lifetime
of the service instance.

Consecutive failures reset following successful
snapshot publication.

Stopping the service does not invalidate the cached
analytical snapshot.

Constraints
-----------
Only one worker thread may execute per service instance.

Refresh intervals must be finite and positive.

The orchestrator performs synchronous processing.

An active analytical execution cannot be forcibly
interrupted during orderly shutdown.

The service instance is intended for one application
process.

Design Decisions
----------------
A dedicated worker thread isolates synchronous
analytical processing from HTTP request handling.

A threading Event supports interruptible waits and
shutdown signaling.

Immutable operational state objects and a threading
lock provide consistent state retrieval.

Fixed-delay scheduling prevents overlapping refreshes
and eliminates scheduling backlog.

Refresh exceptions are logged and recorded in service
operational state.

POC Limitations
---------------
No adaptive refresh scheduling or exponential retry
backoff is implemented.

No refresh execution timeout or cancellation mechanism
is implemented.

The cache and operational state are process-local
and nonpersistent.

The initial refresh is asynchronous relative to service
startup. Consumers may temporarily encounter an
uninitialized cache.

Multiple application worker processes would execute
independent analytical refresh services.

Migration Considerations
------------------------
Formal engineering may introduce independently scheduled
analytical workloads, centralized scheduling, persistent
operational history and shared analytical storage.

Operational failure information should eventually
participate in the Picard system health and notification
subsystems.

Distributed analytical execution may require workload
ownership, coordination and external health monitoring.
"""

import logging
import math

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from threading import Event, Lock, Thread
from time import perf_counter

from analysis_cache import AnalysisCache
from analysis_config import (
    DEFAULT_REFRESH_INTERVAL_SECONDS,
)
from analysis_orchestrator import AnalysisOrchestrator


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AnalysisServiceState:
    """Represent an immutable operational state snapshot."""

    refresh_interval_seconds: float

    running: bool = False
    refresh_in_progress: bool = False

    attempt_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0

    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_failure_at: datetime | None = None

    last_error: str | None = None


class PeriodicAnalysisService:
    """Manage periodic analytical execution and publication."""

    def __init__(
        self,
        orchestrator: AnalysisOrchestrator,
        cache: AnalysisCache,
        *,
        refresh_interval_seconds: float = (
            DEFAULT_REFRESH_INTERVAL_SECONDS
        ),
    ):

        if (
            not math.isfinite(refresh_interval_seconds)
            or refresh_interval_seconds <= 0
        ):
            raise ValueError(
                "Refresh interval must be finite and positive"
            )

        self._orchestrator = orchestrator
        self._cache = cache

        self._stop_event = Event()

        self._lock = Lock()
        self._thread: Thread | None = None

        self._state = AnalysisServiceState(
            refresh_interval_seconds=(
                refresh_interval_seconds
            ),
        )

    def get_state(self) -> AnalysisServiceState:
        """Return the current immutable operational state."""

        with self._lock:
            return self._state

    def start(self) -> None:
        """
        Start the periodic analytical worker.

        Starting an already active service has no effect.
        The initial refresh executes within the worker.
        """

        with self._lock:

            if (
                self._thread is not None
                and self._thread.is_alive()
            ):
                return

            self._stop_event.clear()

            thread = Thread(
                target=self._run,
                name="weather-analysis",
                daemon=False,
            )

            self._thread = thread

            self._state = replace(
                self._state,
                running=True,
            )

            try:
                thread.start()

            except Exception:

                self._thread = None

                self._state = replace(
                    self._state,
                    running=False,
                )

                raise

    def stop(
        self,
        timeout_seconds: float | None = None,
    ) -> bool:
        """
        Request orderly worker shutdown.

        Returns True when the worker has stopped.

        Returns False when the supplied timeout expires
        before the worker finishes.

        An active refresh is allowed to complete.
        """

        with self._lock:

            thread = self._thread

            if thread is None:
                return True

            self._stop_event.set()

        # Joining outside the state lock allows the worker
        # to complete publication and state updates.

        thread.join(timeout=timeout_seconds)

        return not thread.is_alive()

    def _run(self) -> None:
        """Execute refreshes until shutdown is requested."""

        LOGGER.info("Periodic analysis service started")

        try:

            while not self._stop_event.is_set():

                self._refresh()

                interval = (
                    self.get_state()
                    .refresh_interval_seconds
                )

                # Event.wait returns immediately when
                # shutdown is requested.

                if self._stop_event.wait(interval):
                    break

        finally:

            with self._lock:

                self._state = replace(
                    self._state,
                    running=False,
                    refresh_in_progress=False,
                )

            LOGGER.info(
                "Periodic analysis service stopped"
            )

    def _refresh(self) -> None:
        """Execute and publish one analytical refresh."""

        evaluation_time = datetime.now(timezone.utc)

        with self._lock:

            self._state = replace(
                self._state,
                refresh_in_progress=True,
                attempt_count=self._state.attempt_count + 1,
                last_attempt_at=evaluation_time,
            )

        started = perf_counter()

        try:

            results = self._orchestrator.execute(
                evaluation_time=evaluation_time
            )

            duration = perf_counter() - started

            snapshot = self._cache.publish(
                evaluation_time=evaluation_time,
                generated_at=datetime.now(timezone.utc),
                execution_duration_seconds=duration,
                results=results,
            )

        except Exception as error:

            failed_at = datetime.now(timezone.utc)

            with self._lock:

                self._state = replace(
                    self._state,
                    refresh_in_progress=False,
                    failure_count=(
                        self._state.failure_count + 1
                    ),
                    consecutive_failures=(
                        self._state.consecutive_failures + 1
                    ),
                    last_failure_at=failed_at,
                    last_error=(
                        f"{type(error).__name__}: {error}"
                    ),
                )

            LOGGER.exception(
                "Analytical refresh failed"
            )

            return

        with self._lock:

            self._state = replace(
                self._state,
                refresh_in_progress=False,
                success_count=(
                    self._state.success_count + 1
                ),
                consecutive_failures=0,
                last_success_at=snapshot.generated_at,
                last_error=None,
            )

        LOGGER.debug(
            "Published analytical generation %s "
            "containing %s results in %.3f seconds",
            snapshot.generation,
            len(snapshot.results),
            snapshot.execution_duration_seconds,
        )
