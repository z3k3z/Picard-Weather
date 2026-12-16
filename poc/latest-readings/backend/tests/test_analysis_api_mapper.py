"""
Picard Weather - Analytical API Mapper Verification

Role
----
Verify translation of internal analytical contracts
into public analytical and operational API responses.

Verification Requirements
-------------------------
- Preserve analytical result fields and value types.
- Preserve analytical availability statuses.
- Derive reporting durations from window boundaries.
- Resolve sensor names through the sensor registry.
- Preserve deterministic sensor and result ordering.
- Reject unregistered analytical sensor identities.
- Preserve analytical snapshot metadata.
- Support multiple reporting windows.
- Map initialized and uninitialized operational state.
- Preserve snapshot metadata following refresh failures.
- Exclude internal exception descriptions.
- Avoid modification of internal source objects.

Semantics
---------
Mapping translates existing analytical information
without performing additional analytical computation.

Analytical availability is independent of snapshot
publication success.

Operational state and analytical snapshot metadata
are independent inputs to the mapping operation.

Constraints
-----------
All analytical results, snapshots and operational
states are synthetic and deterministic.

No acquisition archive, network access, running
service or system clock dependency is required.

Scope Boundaries
----------------
These tests verify internal-to-public contract
translation.

Analytical correctness, cache publication, service
execution and HTTP behavior are verified separately.

Design Decisions
----------------
Synthetic internal contracts permit independent
verification of mapping behavior.

Public fields are compared explicitly to prevent
unintended exposure of internal implementation details.

POC Limitations
---------------
Sensor metadata is resolved from the current registry.

Tests do not verify historical sensor metadata,
distributed state consistency or API compatibility
across application versions.

Migration Considerations
------------------------
Mapping verification should remain independent of
persistence and analytical execution technologies.

Future verification may incorporate versioned sensor
metadata, analytical provenance, resolution and
data quality information.
"""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from analysis_api_mapper import (
    map_analytical_result,
    map_analysis_snapshot,
    map_analysis_status,
)

from analysis_cache import AnalysisSnapshot

from analysis_models import (
    AnalysisResult,
    AnalysisStatus,
)

from analysis_service import AnalysisServiceState

from sensors import SENSOR_REGISTRY


END = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

START = END - timedelta(hours=24)

GENERATED_AT = END + timedelta(milliseconds=240)


def make_result(**overrides):
    """Construct a deterministic internal analytical result."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "analysis_id": "maximum",
        "value": 68.2,
        "unit": "F",
        "window_start": START,
        "window_end": END,
        "calculated_at": GENERATED_AT,
        "observation_count": 100,
        "status": AnalysisStatus.VALID,
        "first_observed_at": (
            START + timedelta(seconds=10)
        ),
        "last_observed_at": (
            END - timedelta(seconds=10)
        ),
        "result_observed_at": (
            END - timedelta(hours=2)
        ),
    }

    fields.update(overrides)

    return AnalysisResult(**fields)


def make_snapshot(**overrides):
    """Construct an immutable internal analytical snapshot."""

    fields = {
        "generation": 3,
        "evaluation_time": END,
        "generated_at": GENERATED_AT,
        "execution_duration_seconds": 0.24,
        "results": (make_result(),),
    }

    fields.update(overrides)

    return AnalysisSnapshot(**fields)


def make_state(**overrides):
    """Construct a deterministic operational state."""

    fields = {
        "refresh_interval_seconds": 60,
    }

    fields.update(overrides)

    return AnalysisServiceState(**fields)


def test_complete_analytical_field_mapping():

    original = make_result()

    mapped = map_analytical_result(original)

    assert mapped.model_dump() == {
        "measurement_id": original.measurement_id,
        "analysis_id": original.analysis_id,
        "value": original.value,
        "unit": original.unit,
        "status": original.status.value,
        "window_seconds": 86400.0,
        "window_start": original.window_start,
        "window_end": original.window_end,
        "calculated_at": original.calculated_at,
        "observation_count": original.observation_count,
        "first_observed_at": original.first_observed_at,
        "last_observed_at": original.last_observed_at,
        "result_observed_at": original.result_observed_at,
    }


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        0,
        42,
        68.2,
        "stable",
        "42",
        None,
    ],
)
def test_analytical_value_types_preserved(value):

    mapped = map_analytical_result(
        make_result(value=value)
    )

    assert mapped.value == value
    assert type(mapped.value) is type(value)


@pytest.mark.parametrize(
    "status",
    list(AnalysisStatus),
)
def test_analytical_status_mapping(status):

    mapped = map_analytical_result(
        make_result(
            status=status,
            value=(
                68.2
                if status == AnalysisStatus.VALID
                else None
            ),
        )
    )

    assert mapped.status == status.value


@pytest.mark.parametrize(
    "duration",
    [300, 600, 86400, 0.5],
)
def test_reporting_window_duration(duration):

    mapped = map_analytical_result(
        make_result(
            window_start=(
                END - timedelta(seconds=duration)
            ),
        )
    )

    assert mapped.window_seconds == duration


def test_unavailable_observation_context():

    original = make_result(
        value=None,
        status=AnalysisStatus.INSUFFICIENT_DATA,
        observation_count=0,
        first_observed_at=None,
        last_observed_at=None,
        result_observed_at=None,
    )

    mapped = map_analytical_result(original)

    assert mapped.value is None
    assert mapped.status == "insufficient_data"
    assert mapped.observation_count == 0

    assert mapped.first_observed_at is None
    assert mapped.last_observed_at is None
    assert mapped.result_observed_at is None


def test_snapshot_metadata():

    original = make_snapshot()

    mapped = map_analysis_snapshot(original)

    assert mapped.schema_version == "1.0"

    assert mapped.generation == original.generation

    assert mapped.evaluation_time == (
        original.evaluation_time
    )

    assert mapped.generated_at == original.generated_at


def test_sensor_name_resolution():

    original = make_snapshot(
        results=(
            make_result(sensor_id="WS02"),
            make_result(sensor_id="WS04"),
        ),
    )

    mapped = map_analysis_snapshot(original)

    expected_names = {
        sensor.sensor_id: sensor.sensor_name
        for sensor in SENSOR_REGISTRY
        if sensor.sensor_id in {"WS02", "WS04"}
    }

    actual_names = {
        sensor.sensor_id: sensor.sensor_name
        for sensor in mapped.sensors
    }

    assert actual_names == expected_names


def test_sensor_grouping():

    original = make_snapshot(
        results=(
            make_result(sensor_id="WS02"),
            make_result(sensor_id="WS04"),
            make_result(
                sensor_id="WS02",
                analysis_id="minimum",
            ),
        ),
    )

    mapped = map_analysis_snapshot(original)

    counts = {
        sensor.sensor_id: len(sensor.analyses)
        for sensor in mapped.sensors
    }

    assert counts == {
        "WS02": 2,
        "WS04": 1,
    }


def test_sensor_registry_order():

    # Supply results in reverse sensor order.

    original = make_snapshot(
        results=(
            make_result(sensor_id="WS04"),
            make_result(sensor_id="WS02"),
        ),
    )

    mapped = map_analysis_snapshot(original)

    expected_order = [
        sensor.sensor_id
        for sensor in SENSOR_REGISTRY
        if sensor.sensor_id in {"WS02", "WS04"}
    ]

    actual_order = [
        sensor.sensor_id
        for sensor in mapped.sensors
    ]

    assert actual_order == expected_order


def test_relative_result_order():

    original = make_snapshot(
        results=(
            make_result(
                sensor_id="WS02",
                analysis_id="maximum",
            ),
            make_result(sensor_id="WS04"),
            make_result(
                sensor_id="WS02",
                analysis_id="minimum",
            ),
            make_result(
                sensor_id="WS02",
                analysis_id="trend",
                value="stable",
                unit="",
            ),
        ),
    )

    mapped = map_analysis_snapshot(original)

    outdoor = next(
        sensor
        for sensor in mapped.sensors
        if sensor.sensor_id == "WS02"
    )

    assert [
        result.analysis_id
        for result in outdoor.analyses
    ] == [
        "maximum",
        "minimum",
        "trend",
    ]


def test_sensor_without_results_omitted():

    original = make_snapshot(
        results=(
            make_result(sensor_id="WS02"),
        ),
    )

    mapped = map_analysis_snapshot(original)

    assert len(mapped.sensors) == 1
    assert mapped.sensors[0].sensor_id == "WS02"


def test_unknown_sensor_rejected():

    original = make_snapshot(
        results=(
            make_result(sensor_id="UNKNOWN"),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Unknown analytical sensor: UNKNOWN",
    ):

        map_analysis_snapshot(original)


def test_multiple_reporting_windows_preserved():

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

    mapped = map_analysis_snapshot(
        make_snapshot(results=(short, long))
    )

    results = mapped.sensors[0].analyses

    assert len(results) == 2

    assert [
        result.window_seconds
        for result in results
    ] == [600, 86400]

    assert [
        result.value
        for result in results
    ] == [50, 75]


def test_unavailable_results_retained():

    original = make_snapshot(
        results=(
            make_result(),
            make_result(
                analysis_id="trend",
                value=None,
                status=AnalysisStatus.STALE_DATA,
            ),
        ),
    )

    mapped = map_analysis_snapshot(original)

    results = mapped.sensors[0].analyses

    assert len(results) == 2

    assert results[0].status == "valid"
    assert results[1].status == "stale_data"
    assert results[1].value is None


def test_uninitialized_operational_mapping():

    state = make_state()

    mapped = map_analysis_status(
        state,
        None,
    )

    assert mapped.schema_version == "1.0"

    assert not mapped.running
    assert not mapped.refresh_in_progress

    assert mapped.refresh_interval_seconds == 60

    assert mapped.attempt_count == 0
    assert mapped.success_count == 0
    assert mapped.failure_count == 0
    assert mapped.consecutive_failures == 0

    assert mapped.last_attempt_at is None
    assert mapped.last_success_at is None
    assert mapped.last_failure_at is None

    assert mapped.current_generation is None
    assert mapped.current_evaluation_time is None
    assert mapped.current_generated_at is None

    assert mapped.last_execution_duration_seconds is None


def test_active_operational_mapping():

    snapshot = make_snapshot()

    state = make_state(
        running=True,
        refresh_in_progress=True,
        refresh_interval_seconds=30,
        attempt_count=5,
        success_count=3,
        failure_count=1,
        consecutive_failures=0,
        last_attempt_at=END + timedelta(seconds=30),
        last_success_at=GENERATED_AT,
        last_failure_at=END - timedelta(seconds=30),
    )

    mapped = map_analysis_status(
        state,
        snapshot,
    )

    assert mapped.model_dump() == {
        "schema_version": "1.0",
        "running": state.running,
        "refresh_in_progress": state.refresh_in_progress,
        "refresh_interval_seconds": 30.0,
        "attempt_count": state.attempt_count,
        "success_count": state.success_count,
        "failure_count": state.failure_count,
        "consecutive_failures": state.consecutive_failures,
        "last_attempt_at": state.last_attempt_at,
        "last_success_at": state.last_success_at,
        "last_failure_at": state.last_failure_at,
        "current_generation": snapshot.generation,
        "current_evaluation_time": snapshot.evaluation_time,
        "current_generated_at": snapshot.generated_at,
        "last_execution_duration_seconds": (
            snapshot.execution_duration_seconds
        ),
    }


def test_initial_failure_without_snapshot():

    state = make_state(
        running=True,
        attempt_count=1,
        failure_count=1,
        consecutive_failures=1,
        last_attempt_at=END,
        last_failure_at=GENERATED_AT,
        last_error="Synthetic archive failure",
    )

    mapped = map_analysis_status(
        state,
        None,
    )

    assert mapped.running
    assert mapped.failure_count == 1
    assert mapped.consecutive_failures == 1

    assert mapped.current_generation is None
    assert mapped.last_success_at is None

    assert mapped.last_execution_duration_seconds is None


def test_failed_refresh_preserves_snapshot_metadata():

    snapshot = make_snapshot()

    state = make_state(
        running=True,
        attempt_count=5,
        success_count=3,
        failure_count=2,
        consecutive_failures=2,
        last_success_at=GENERATED_AT,
        last_failure_at=END + timedelta(seconds=120),
        last_error="Synthetic refresh failure",
    )

    mapped = map_analysis_status(
        state,
        snapshot,
    )

    assert mapped.failure_count == 2
    assert mapped.consecutive_failures == 2

    assert mapped.current_generation == 3

    assert mapped.current_evaluation_time == END
    assert mapped.current_generated_at == GENERATED_AT

    assert mapped.last_execution_duration_seconds == 0.24


def test_internal_exception_description_excluded():

    state = make_state(
        last_error="Sensitive internal exception details",
    )

    mapped = map_analysis_status(
        state,
        None,
    )

    assert "last_error" not in mapped.model_dump()

    assert (
        state.last_error
        not in mapped.model_dump_json()
    )


def test_mapping_does_not_modify_source():

    snapshot = make_snapshot()

    original_result = snapshot.results[0]

    mapped = map_analysis_snapshot(snapshot)

    # Public response objects may be modified without
    # affecting the immutable internal snapshot.

    mapped.generation = 99
    mapped.sensors[0].analyses[0].value = -99
    mapped.sensors.clear()

    assert snapshot.generation == 3
    assert len(snapshot.results) == 1

    assert snapshot.results[0] is original_result
    assert original_result.value == 68.2


def test_repeated_mapping_is_independent():

    snapshot = make_snapshot()

    first = map_analysis_snapshot(snapshot)
    second = map_analysis_snapshot(snapshot)

    assert first == second
    assert first is not second

    first.sensors[0].analyses[0].value = -99

    assert second.sensors[0].analyses[0].value == 68.2

    assert snapshot.results[0].value == 68.2
