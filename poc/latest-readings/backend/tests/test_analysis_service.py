"""
Picard Weather - Periodic Analytical Service Verification

Role
----
Verify the operational lifecycle and failure resilience
of the periodic analytical refresh service.

Verification Requirements
-------------------------
- Validate refresh interval configuration.
- Execute an initial refresh automatically.
- Execute subsequent refreshes periodically.
- Prevent overlapping analytical executions.
- Prevent duplicate worker startup.
- Maintain consistent operational counters.
- Preserve successful snapshots during refresh failures.
- Record execution and publication failures.
- Recover automatically following transient failures.
- Support orderly shutdown and restart.
- Preserve snapshots following service shutdown.

Semantics
---------
A refresh attempt includes analytical execution and
snapshot publication.

An unexpected execution or publication exception
constitutes a failed refresh.

A failed refresh shall not invalidate the previous
successfully published snapshot.

Consecutive failure counts reset following successful
publication, while cumulative failure counts are retained.

Service shutdown permits an active refresh to complete.

Operational counters persist across restarts of the
same service instance.

Constraints
-----------
Tests use synthetic analytical workloads.

No production archive, RF hardware, network access
or persistent application service is required.

Thread synchronization uses events and bounded waits.

Every test that starts a worker is responsible for
orderly worker cleanup.

Design Decisions
----------------
Synthetic orchestrators support deterministic failure
injection and controlled execution blocking.

Operational state is examined independently of cached
analytical results.

Short refresh intervals are used exclusively to verify
periodic behavior without lengthy test execution.

POC Limitations
---------------
Lifecycle tests necessarily depend on real thread
scheduling and elapsed time.

Tests verify representative execution and failure
scenarios rather than exhaustive thread interleavings.

No execution cancellation or forced worker termination
is implemented.

Migration Considerations
------------------------
Formal service verification should incorporate sustained
operation, execution timeouts, persistent operational
history, distributed scheduling and workload ownership.

Refresh failure information should eventually participate
in the Picard system health and notification subsystems.
"""

import time

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from threading import Event, Lock

import pytest

from analysis_cache import AnalysisCache
from analysis_models import AnalysisResult, AnalysisStatus
from analysis_service import PeriodicAnalysisService


class SyntheticOrchestrator:
    """
    Supply synthetic analytical results with controlled
    execution failures and optional execution blocking.
    """

    def __init__(
        self,
        *,
        failing_calls=(),
        invalid_calls=(),
        blocked_calls=(),
    ):

        self.failing_calls = set(failing_calls)
        self.invalid_calls = set(invalid_calls)
        self.blocked_calls = set(blocked_calls)

        self.call_count = 0
        self.active_count = 0
        self.maximum_active_count = 0

        self.lock = Lock()
        self.entered = Event()
        self.release = Event()

    def execute(self, evaluation_time=None):

        with self.lock:

            self.call_count += 1
            call = self.call_count

            self.active_count += 1

            self.maximum_active_count = max(
                self.maximum_active_count,
                self.active_count,
            )

        try:

            if call in self.blocked_calls:

                self.entered.set()

                if not self.release.wait(timeout=5):

                    raise TimeoutError(
                        "Synthetic execution was not released"
                    )

            if call in self.failing_calls:

                raise OSError(
                    f"Synthetic execution failure {call}"
                )

            if call in self.invalid_calls:

                # Empty workloads are rejected by the cache.

                return ()

            return (
                AnalysisResult(
                    sensor_id="WS02",
                    measurement_id="temperature",
                    analysis_id="minimum",
                    value=float(call),
                    unit="F",
                    window_start=(
                        evaluation_time
                        - timedelta(hours=24)
                    ),
                    window_end=evaluation_time,
                    calculated_at=datetime.now(
                        timezone.utc
                    ),
                    observation_count=10,
                    status=AnalysisStatus.VALID,
                ),
            )

        finally:

            with self.lock:
                self.active_count -= 1


def wait_until(predicate, timeout=5):
    """Wait for an observable condition within a bounded period."""

    deadline = time.monotonic() + timeout

    while not predicate():

        if time.monotonic() >= deadline:

            pytest.fail(
                "Timed out waiting for service condition"
            )

        time.sleep(0.005)


@pytest.fixture
def make_service():
    """Construct services and guarantee worker cleanup."""

    instances = []

    def factory(
        orchestrator=None,
        interval=0.05,
    ):

        if orchestrator is None:
            orchestrator = SyntheticOrchestrator()

        cache = AnalysisCache()

        service = PeriodicAnalysisService(
            orchestrator=orchestrator,
            cache=cache,
            refresh_interval_seconds=interval,
        )

        instances.append(
            (service, orchestrator)
        )

        return service, cache, orchestrator

    yield factory

    for service, orchestrator in instances:

        # Release any intentionally blocked execution
        # before attempting worker shutdown.

        orchestrator.release.set()

        assert service.stop(timeout_seconds=5)


def test_initial_service_state(make_service):

    service, cache, _ = make_service()

    state = service.get_state()

    assert state.running is False
    assert state.refresh_in_progress is False

    assert state.attempt_count == 0
    assert state.success_count == 0
    assert state.failure_count == 0
    assert state.consecutive_failures == 0

    assert state.last_attempt_at is None
    assert state.last_success_at is None
    assert state.last_failure_at is None
    assert state.last_error is None

    assert cache.get() is None


def test_default_refresh_interval():

    service = PeriodicAnalysisService(
        orchestrator=SyntheticOrchestrator(),
        cache=AnalysisCache(),
    )

    assert (
        service.get_state().refresh_interval_seconds
        == 60
    )


def test_custom_refresh_interval(make_service):

    service, _, _ = make_service(interval=12.5)

    assert (
        service.get_state().refresh_interval_seconds
        == 12.5
    )


@pytest.mark.parametrize(
    "interval",
    [
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_refresh_interval(interval):

    with pytest.raises(ValueError):

        PeriodicAnalysisService(
            orchestrator=SyntheticOrchestrator(),
            cache=AnalysisCache(),
            refresh_interval_seconds=interval,
        )


def test_operational_state_immutability(make_service):

    service, _, _ = make_service()

    state = service.get_state()

    with pytest.raises(FrozenInstanceError):
        state.success_count = 99


def test_initial_refresh(make_service):

    service, cache, _ = make_service(
        interval=60,
    )

    service.start()

    wait_until(
        lambda: service.get_state().success_count == 1
    )

    snapshot = cache.get()
    state = service.get_state()

    assert state.running
    assert snapshot.generation == 1
    assert state.attempt_count == 1
    assert state.failure_count == 0
    assert state.last_success_at == snapshot.generated_at


def test_periodic_refresh(make_service):

    service, cache, _ = make_service()

    service.start()

    wait_until(
        lambda: service.get_state().success_count >= 4
    )

    assert service.stop(timeout_seconds=5)

    state = service.get_state()

    assert state.success_count >= 4
    assert state.failure_count == 0

    assert cache.get().generation == state.success_count


def test_duplicate_startup_and_execution_serialization(
    make_service,
):

    orchestrator = SyntheticOrchestrator(
        blocked_calls={1},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    assert orchestrator.entered.wait(timeout=5)

    # Repeated startup requests must not create
    # additional analytical worker threads.

    service.start()
    service.start()
    service.start()

    assert service.get_state().refresh_in_progress
    assert service.get_state().attempt_count == 1

    assert cache.get() is None
    assert orchestrator.call_count == 1
    assert orchestrator.maximum_active_count == 1

    orchestrator.release.set()

    wait_until(
        lambda: service.get_state().success_count >= 3
    )

    assert service.stop(timeout_seconds=5)

    assert orchestrator.maximum_active_count == 1


def test_initial_execution_failure(make_service):

    orchestrator = SyntheticOrchestrator(
        failing_calls={1},
    )

    service, cache, _ = make_service(
        orchestrator,
        interval=60,
    )

    service.start()

    wait_until(
        lambda: service.get_state().failure_count == 1
    )

    state = service.get_state()

    assert state.running
    assert state.attempt_count == 1
    assert state.success_count == 0
    assert state.consecutive_failures == 1

    assert state.last_success_at is None
    assert state.last_failure_at is not None
    assert "OSError" in state.last_error

    assert cache.get() is None


def test_failed_refresh_preserves_snapshot(make_service):

    orchestrator = SyntheticOrchestrator(
        failing_calls={2},
        blocked_calls={3},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    # Blocking the third attempt allows examination
    # of the state following the second attempt.

    assert orchestrator.entered.wait(timeout=5)

    state = service.get_state()
    snapshot = cache.get()

    assert snapshot.generation == 1
    assert snapshot.results[0].value == 1.0

    assert state.success_count == 1
    assert state.failure_count == 1
    assert state.consecutive_failures == 1

    assert state.last_success_at == snapshot.generated_at
    assert state.last_failure_at is not None
    assert "Synthetic execution failure 2" in state.last_error


def test_consecutive_failures_and_recovery(make_service):

    orchestrator = SyntheticOrchestrator(
        failing_calls={2, 3},
        blocked_calls={4},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    assert orchestrator.entered.wait(timeout=5)

    failed_state = service.get_state()

    assert failed_state.success_count == 1
    assert failed_state.failure_count == 2
    assert failed_state.consecutive_failures == 2

    assert cache.get().generation == 1

    orchestrator.release.set()

    wait_until(
        lambda: service.get_state().success_count >= 2
    )

    assert service.stop(timeout_seconds=5)

    recovered_state = service.get_state()

    assert recovered_state.success_count >= 2
    assert recovered_state.failure_count == 2
    assert recovered_state.consecutive_failures == 0

    assert recovered_state.last_error is None

    # Historical failure information remains available.

    assert (
        recovered_state.last_failure_at
        == failed_state.last_failure_at
    )

    assert (
        cache.get().generation
        == recovered_state.success_count
    )


def test_publication_failure(make_service):

    orchestrator = SyntheticOrchestrator(
        invalid_calls={2},
        blocked_calls={3},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    assert orchestrator.entered.wait(timeout=5)

    state = service.get_state()

    assert state.success_count == 1
    assert state.failure_count == 1
    assert state.consecutive_failures == 1

    assert "ValueError" in state.last_error
    assert cache.get().generation == 1


def test_stop_before_start(make_service):

    service, cache, _ = make_service()

    assert service.stop(timeout_seconds=1)

    assert not service.get_state().running
    assert cache.get() is None


def test_orderly_shutdown(make_service):

    service, cache, _ = make_service(
        interval=60,
    )

    service.start()

    wait_until(
        lambda: service.get_state().success_count == 1
    )

    snapshot = cache.get()

    # Shutdown must interrupt the configured waiting
    # period rather than wait the full 60 seconds.

    assert service.stop(timeout_seconds=2)

    state = service.get_state()

    assert not state.running
    assert not state.refresh_in_progress

    assert state.attempt_count == 1
    assert state.success_count == 1

    assert cache.get() is snapshot


def test_shutdown_timeout_and_active_refresh_completion(
    make_service,
):

    orchestrator = SyntheticOrchestrator(
        blocked_calls={1},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    assert orchestrator.entered.wait(timeout=5)

    # An active execution cannot be forcibly interrupted.

    assert not service.stop(timeout_seconds=0.01)

    assert service.get_state().running
    assert service.get_state().refresh_in_progress

    assert cache.get() is None

    orchestrator.release.set()

    assert service.stop(timeout_seconds=5)

    state = service.get_state()

    assert not state.running
    assert not state.refresh_in_progress

    assert state.success_count == 1
    assert state.failure_count == 0

    assert cache.get().generation == 1


def test_restart_preserves_state_and_cache(make_service):

    service, cache, _ = make_service(
        interval=60,
    )

    service.start()

    wait_until(
        lambda: service.get_state().success_count == 1
    )

    assert service.stop(timeout_seconds=5)

    original = cache.get()

    assert original.generation == 1

    service.start()

    wait_until(
        lambda: service.get_state().success_count == 2
    )

    assert service.stop(timeout_seconds=5)

    state = service.get_state()

    assert state.attempt_count == 2
    assert state.success_count == 2
    assert state.failure_count == 0

    assert cache.get().generation == 2

    assert original.generation == 1


def test_operational_counter_consistency(make_service):

    orchestrator = SyntheticOrchestrator(
        failing_calls={1, 3},
    )

    service, cache, _ = make_service(
        orchestrator,
    )

    service.start()

    wait_until(
        lambda: service.get_state().attempt_count >= 5
    )

    assert service.stop(timeout_seconds=5)

    state = service.get_state()

    assert state.failure_count == 2

    assert state.attempt_count == (
        state.success_count + state.failure_count
    )

    assert state.attempt_count == orchestrator.call_count

    assert cache.get().generation == state.success_count

    assert not state.refresh_in_progress
    assert not state.running
