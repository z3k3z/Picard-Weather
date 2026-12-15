"""
Picard Weather - Analytical Cache Verification

Role
----
Verify analytical snapshot integrity, publication
semantics and concurrent cache access.

Verification Requirements
-------------------------
- Distinguish an uninitialized cache from a published
  analytical snapshot.
- Publish immutable analytical result collections.
- Assign sequential snapshot generation identifiers.
- Preserve previously retrieved snapshot references.
- Validate snapshot timestamps and execution duration.
- Reject duplicate analytical result identities.
- Preserve multiple reporting windows for the same
  analytical operation.
- Retain the previous snapshot following failed publication.
- Support consistent concurrent snapshot retrieval.
- Serialize concurrent snapshot publications.
- Preserve unavailable analytical results.

Semantics
---------
A snapshot represents a successfully completed analytical
workload, independent of individual result availability.

Publication replaces the current snapshot reference
without modifying previously published snapshots.

Failed publication must not increment the generation
identifier or replace the current snapshot.

Constraints
-----------
All analytical results and timestamps are synthetic.

No production archive, acquisition service, network
access or system clock dependency is permitted.

Concurrency tests use bounded execution and do not
depend on arbitrary sleep intervals.

Scope Boundaries
----------------
These tests verify snapshot storage and publication.

Analytical correctness, workload completeness,
periodic scheduling and refresh failure recovery
are verified separately.

POC Limitations
---------------
Concurrent tests verify observable cache consistency
under representative thread contention. They do not
constitute exhaustive concurrency verification.

The cache is process-local and nonpersistent.

Migration Considerations
------------------------
Atomic publication and immutable snapshot semantics
should remain applicable to future persistent or
distributed analytical result storage.

Formal verification should address cross-process
consistency, workload versioning and recovery semantics.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest

from analysis_cache import AnalysisCache
from analysis_models import AnalysisResult, AnalysisStatus


END = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

START = END - timedelta(hours=24)

GENERATED_AT = END + timedelta(seconds=1)


def make_result(**overrides):
    """Construct a deterministic analytical result."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "analysis_id": "minimum",
        "value": 60.5,
        "unit": "F",
        "window_start": START,
        "window_end": END,
        "calculated_at": GENERATED_AT,
        "observation_count": 100,
        "status": AnalysisStatus.VALID,
    }

    fields.update(overrides)

    return AnalysisResult(**fields)


def publish(cache, **overrides):
    """Publish a deterministic analytical snapshot."""

    fields = {
        "evaluation_time": END,
        "generated_at": GENERATED_AT,
        "execution_duration_seconds": 0.24,
        "results": [make_result()],
    }

    fields.update(overrides)

    return cache.publish(**fields)


def test_initial_cache_state():

    cache = AnalysisCache()

    assert cache.get() is None


def test_initial_publication():

    cache = AnalysisCache()

    result = make_result()

    snapshot = publish(
        cache,
        results=[result],
    )

    assert snapshot.generation == 1
    assert snapshot.evaluation_time == END
    assert snapshot.generated_at == GENERATED_AT
    assert snapshot.execution_duration_seconds == 0.24
    assert snapshot.results == (result,)

    assert cache.get() is snapshot


def test_sequential_generations():

    cache = AnalysisCache()

    snapshots = [
        publish(cache)
        for _ in range(5)
    ]

    assert [
        snapshot.generation
        for snapshot in snapshots
    ] == [1, 2, 3, 4, 5]

    assert cache.get() is snapshots[-1]


def test_snapshot_replacement():

    cache = AnalysisCache()

    first = publish(
        cache,
        results=[make_result(value=60)],
    )

    second = publish(
        cache,
        results=[make_result(value=65)],
    )

    assert cache.get() is second
    assert first is not second

    assert first.generation == 1
    assert second.generation == 2

    assert first.results[0].value == 60
    assert second.results[0].value == 65


def test_source_collection_isolation():

    cache = AnalysisCache()

    source = [make_result()]

    snapshot = publish(
        cache,
        results=source,
    )

    source.clear()

    assert len(snapshot.results) == 1
    assert isinstance(snapshot.results, tuple)


def test_snapshot_immutability():

    cache = AnalysisCache()

    snapshot = publish(cache)

    with pytest.raises(FrozenInstanceError):
        snapshot.generation = 99


def test_result_collection_immutability():

    cache = AnalysisCache()

    snapshot = publish(cache)

    with pytest.raises(TypeError):
        snapshot.results[0] = make_result(value=99)


def test_contained_result_immutability():

    cache = AnalysisCache()

    snapshot = publish(cache)

    with pytest.raises(FrozenInstanceError):
        snapshot.results[0].value = 99


def test_timestamp_normalization():

    cache = AnalysisCache()

    offset = timezone(timedelta(hours=-5))

    snapshot = publish(
        cache,
        evaluation_time=END.astimezone(offset),
        generated_at=GENERATED_AT.astimezone(offset),
    )

    assert snapshot.evaluation_time == END
    assert snapshot.generated_at == GENERATED_AT

    assert snapshot.evaluation_time.tzinfo == timezone.utc
    assert snapshot.generated_at.tzinfo == timezone.utc


@pytest.mark.parametrize(
    "field",
    ["evaluation_time", "generated_at"],
)
def test_naive_timestamps_rejected(field):

    cache = AnalysisCache()

    timestamp = END.replace(tzinfo=None)

    with pytest.raises(ValueError):

        publish(
            cache,
            **{field: timestamp},
        )

    assert cache.get() is None


def test_generation_preceding_evaluation_rejected():

    cache = AnalysisCache()

    with pytest.raises(ValueError):

        publish(
            cache,
            generated_at=END - timedelta(seconds=1),
        )

    assert cache.get() is None


def test_equal_generation_and_evaluation_allowed():

    cache = AnalysisCache()

    snapshot = publish(
        cache,
        generated_at=END,
    )

    assert snapshot.generated_at == (
        snapshot.evaluation_time
    )


@pytest.mark.parametrize(
    "duration",
    [
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_execution_duration_rejected(duration):

    cache = AnalysisCache()

    with pytest.raises(ValueError):

        publish(
            cache,
            execution_duration_seconds=duration,
        )

    assert cache.get() is None


def test_zero_execution_duration_allowed():

    cache = AnalysisCache()

    snapshot = publish(
        cache,
        execution_duration_seconds=0,
    )

    assert snapshot.execution_duration_seconds == 0


def test_empty_result_collection_rejected():

    cache = AnalysisCache()

    with pytest.raises(ValueError):

        publish(
            cache,
            results=[],
        )

    assert cache.get() is None


def test_inconsistent_evaluation_boundary_rejected():

    cache = AnalysisCache()

    inconsistent = make_result(
        window_end=END - timedelta(seconds=1),
    )

    with pytest.raises(ValueError):

        publish(
            cache,
            results=[make_result(), inconsistent],
        )

    assert cache.get() is None


def test_duplicate_result_identity_rejected():

    cache = AnalysisCache()

    first = make_result(value=60)

    second = make_result(value=65)

    # Different values do not establish distinct
    # analytical result identities.

    with pytest.raises(ValueError):

        publish(
            cache,
            results=[first, second],
        )

    assert cache.get() is None


def test_multiple_reporting_windows_allowed():

    cache = AnalysisCache()

    short = make_result(
        measurement_id="reception",
        analysis_id="reception_reliability",
        unit="%",
        value=50,
        window_start=END - timedelta(minutes=10),
    )

    long = replace(
        short,
        value=75,
        window_start=START,
    )

    snapshot = publish(
        cache,
        results=[short, long],
    )

    assert len(snapshot.results) == 2

    assert snapshot.results[0].value == 50
    assert snapshot.results[1].value == 75


def test_unavailable_results_preserved():

    cache = AnalysisCache()

    valid = make_result()

    unavailable = make_result(
        analysis_id="trend",
        value=None,
        unit="",
        observation_count=0,
        status=AnalysisStatus.INSUFFICIENT_DATA,
    )

    snapshot = publish(
        cache,
        results=[valid, unavailable],
    )

    assert len(snapshot.results) == 2

    assert snapshot.results[1].value is None

    assert snapshot.results[1].status == (
        AnalysisStatus.INSUFFICIENT_DATA
    )


@pytest.mark.parametrize(
    "invalid_fields",
    [
        {"results": []},
        {"execution_duration_seconds": -1},
        {"generated_at": END - timedelta(seconds=1)},
    ],
)
def test_failed_publication_preserves_snapshot(
    invalid_fields,
):

    cache = AnalysisCache()

    original = publish(cache)

    with pytest.raises(ValueError):

        publish(
            cache,
            **invalid_fields,
        )

    assert cache.get() is original
    assert cache.get().generation == 1

    recovered = publish(cache)

    assert recovered.generation == 2
    assert cache.get() is recovered


def test_concurrent_publications():

    cache = AnalysisCache()

    worker_count = 8

    barrier = Barrier(worker_count)

    def worker(index):

        barrier.wait(timeout=5)

        return publish(
            cache,
            results=[make_result(value=index)],
        )

    with ThreadPoolExecutor(
        max_workers=worker_count
    ) as executor:

        futures = [
            executor.submit(worker, index)
            for index in range(worker_count)
        ]

        snapshots = [
            future.result(timeout=10)
            for future in futures
        ]

    assert sorted(
        snapshot.generation
        for snapshot in snapshots
    ) == list(range(1, worker_count + 1))

    assert cache.get().generation == worker_count


def test_concurrent_readers_and_publisher():

    cache = AnalysisCache()

    def generation_results(marker):

        return [
            make_result(
                analysis_id="minimum",
                value=marker,
            ),
            make_result(
                analysis_id="maximum",
                value=marker,
            ),
        ]

    publish(
        cache,
        results=generation_results(1),
    )

    reader_count = 4
    publication_count = 20

    barrier = Barrier(reader_count + 1)

    def writer():

        for marker in range(
            2,
            publication_count + 2,
        ):

            barrier.wait(timeout=5)

            publish(
                cache,
                results=generation_results(marker),
            )

            barrier.wait(timeout=5)

    def reader():

        previous_generation = 0

        for _ in range(publication_count):

            barrier.wait(timeout=5)

            snapshot = cache.get()

            assert snapshot is not None

            assert (
                snapshot.generation
                >= previous_generation
            )

            assert len(snapshot.results) == 2

            # Both results must belong to the same
            # completed publication generation.

            assert all(
                result.value == snapshot.generation
                for result in snapshot.results
            )

            previous_generation = snapshot.generation

            barrier.wait(timeout=5)

    with ThreadPoolExecutor(
        max_workers=reader_count + 1
    ) as executor:

        futures = [executor.submit(writer)]

        futures.extend(
            executor.submit(reader)
            for _ in range(reader_count)
        )

        for future in futures:
            future.result(timeout=15)

    assert cache.get().generation == (
        publication_count + 1
    )
