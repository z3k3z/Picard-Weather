"""
Picard Weather - Analytical API Contract Verification

Role
----
Verify the public analytical and operational response
contracts independently of HTTP infrastructure.

Verification Requirements
-------------------------
- Preserve supported analytical value types.
- Preserve unavailable values during serialization.
- Enforce the public analytical status vocabulary.
- Validate timezone-aware temporal metadata.
- Validate reporting window durations.
- Validate observation and operational counters.
- Preserve independent API schema version identifiers.
- Support uninitialized operational state.
- Exclude internal exception descriptions.

Semantics
---------
Public API contracts are independent of internal
analytical, cache and service implementation structures.

A null analytical value is distinct from zero.

An unavailable analytical result does not invalidate
the containing analytical response.

Constraints
-----------
Tests use deterministic synthetic values and timestamps.

No archive access, network access, running service
or system clock dependency is required.

Scope Boundaries
----------------
These tests verify public response model behavior.

Mapping, HTTP behavior and application lifecycle
management are verified separately.

POC Limitations
---------------
Public models primarily enforce field-level constraints.

Cross-field analytical consistency remains the
responsibility of upstream application components.

Migration Considerations
------------------------
Formal API verification should address backward
compatibility, schema evolution and comprehensive
semantic validation.
"""

import json

from datetime import datetime, timedelta, timezone

import pytest

from pydantic import ValidationError

from analysis_api_models import (
    AnalyticalResult,
    SensorAnalyses,
    AnalysisResponse,
    AnalysisStatusResponse,
)


END = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

START = END - timedelta(hours=24)

GENERATED_AT = END + timedelta(milliseconds=240)


def make_result(**overrides):
    """Construct a deterministic public analytical result."""

    fields = {
        "measurement_id": "temperature",
        "analysis_id": "maximum",
        "value": 68.2,
        "unit": "F",
        "status": "valid",
        "window_seconds": 86400,
        "window_start": START,
        "window_end": END,
        "calculated_at": GENERATED_AT,
        "observation_count": 100,
    }

    fields.update(overrides)

    return AnalyticalResult(**fields)


def make_response(**overrides):
    """Construct a deterministic analytical response."""

    fields = {
        "generation": 1,
        "evaluation_time": END,
        "generated_at": GENERATED_AT,
        "sensors": [
            SensorAnalyses(
                sensor_id="WS02",
                sensor_name="Outdoor Weather Station",
                analyses=[make_result()],
            ),
        ],
    }

    fields.update(overrides)

    return AnalysisResponse(**fields)


def make_status(**overrides):
    """Construct an initially inactive operational response."""

    fields = {
        "running": False,
        "refresh_in_progress": False,
        "refresh_interval_seconds": 60,
        "attempt_count": 0,
        "success_count": 0,
        "failure_count": 0,
        "consecutive_failures": 0,
    }

    fields.update(overrides)

    return AnalysisStatusResponse(**fields)


def test_analytical_result_construction():

    result = make_result()

    assert result.measurement_id == "temperature"
    assert result.analysis_id == "maximum"

    assert result.value == 68.2
    assert result.unit == "F"
    assert result.status == "valid"

    assert result.window_seconds == 86400
    assert result.window_start == START
    assert result.window_end == END

    assert result.calculated_at == GENERATED_AT
    assert result.observation_count == 100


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
def test_analytical_value_type_preservation(value):

    result = make_result(value=value)

    assert type(result.value) is type(value)

    payload = json.loads(
        result.model_dump_json()
    )

    assert type(payload["value"]) is type(value)
    assert payload["value"] == value


@pytest.mark.parametrize(
    "status",
    [
        "valid",
        "insufficient_data",
        "stale_data",
        "not_applicable",
        "invalid_data",
    ],
)
def test_supported_analytical_statuses(status):

    result = make_result(status=status)

    assert result.status == status

    assert json.loads(
        result.model_dump_json()
    )["status"] == status


def test_unknown_analytical_status_rejected():

    with pytest.raises(ValidationError):

        make_result(status="unknown")


def test_unavailable_analytical_result():

    result = make_result(
        analysis_id="trend",
        value=None,
        status="insufficient_data",
        observation_count=0,
    )

    payload = json.loads(
        result.model_dump_json()
    )

    assert payload["value"] is None

    assert payload["status"] == (
        "insufficient_data"
    )

    assert payload["observation_count"] == 0


def test_optional_observation_context():

    result = make_result()

    payload = json.loads(
        result.model_dump_json()
    )

    assert payload["first_observed_at"] is None
    assert payload["last_observed_at"] is None
    assert payload["result_observed_at"] is None


def test_populated_observation_context():

    first = START + timedelta(seconds=10)
    last = END - timedelta(seconds=10)
    selected = END - timedelta(hours=2)

    result = make_result(
        first_observed_at=first,
        last_observed_at=last,
        result_observed_at=selected,
    )

    restored = AnalyticalResult.model_validate_json(
        result.model_dump_json()
    )

    assert restored.first_observed_at == first
    assert restored.last_observed_at == last
    assert restored.result_observed_at == selected


@pytest.mark.parametrize(
    "field",
    [
        "window_start",
        "window_end",
        "calculated_at",
        "first_observed_at",
        "last_observed_at",
        "result_observed_at",
    ],
)
def test_naive_result_timestamp_rejected(field):

    with pytest.raises(ValidationError):

        make_result(
            **{
                field: END.replace(tzinfo=None),
            }
        )


@pytest.mark.parametrize(
    "duration",
    [0, -1],
)
def test_nonpositive_window_rejected(duration):

    with pytest.raises(ValidationError):

        make_result(window_seconds=duration)


def test_fractional_reporting_window():

    result = make_result(
        window_seconds=0.5,
        window_start=END - timedelta(seconds=0.5),
    )

    assert result.window_seconds == 0.5


def test_negative_observation_count_rejected():

    with pytest.raises(ValidationError):

        make_result(observation_count=-1)


def test_zero_observation_count_allowed():

    result = make_result(
        observation_count=0,
        status="insufficient_data",
        value=None,
    )

    assert result.observation_count == 0


def test_sensor_grouping():

    response = make_response()

    assert len(response.sensors) == 1

    sensor = response.sensors[0]

    assert sensor.sensor_id == "WS02"

    assert sensor.sensor_name == (
        "Outdoor Weather Station"
    )

    assert len(sensor.analyses) == 1

    assert sensor.analyses[0].value == 68.2


def test_multiple_reporting_windows():

    short = make_result(
        measurement_id="reception",
        analysis_id="reception_reliability",
        unit="%",
        value=50,
        window_seconds=600,
        window_start=END - timedelta(minutes=10),
    )

    long = make_result(
        measurement_id="reception",
        analysis_id="reception_reliability",
        unit="%",
        value=75,
    )

    sensor = SensorAnalyses(
        sensor_id="WS02",
        sensor_name="Outdoor Weather Station",
        analyses=[short, long],
    )

    response = make_response(sensors=[sensor])

    assert len(response.sensors[0].analyses) == 2

    assert [
        result.window_seconds
        for result in response.sensors[0].analyses
    ] == [600, 86400]


def test_snapshot_metadata():

    response = make_response()

    assert response.schema_version == "1.0"
    assert response.generation == 1
    assert response.evaluation_time == END
    assert response.generated_at == GENERATED_AT


@pytest.mark.parametrize("generation", [0, -1])
def test_invalid_snapshot_generation_rejected(generation):

    with pytest.raises(ValidationError):

        make_response(generation=generation)


@pytest.mark.parametrize(
    "field",
    ["evaluation_time", "generated_at"],
)
def test_naive_snapshot_timestamp_rejected(field):

    with pytest.raises(ValidationError):

        make_response(
            **{
                field: END.replace(tzinfo=None),
            }
        )


def test_analytical_schema_version_rejected():

    with pytest.raises(ValidationError):

        make_response(schema_version="2.0")


def test_analytical_response_round_trip():

    original = make_response()

    restored = AnalysisResponse.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


def test_initial_operational_state():

    state = make_status()

    assert state.schema_version == "1.0"

    assert not state.running
    assert not state.refresh_in_progress

    assert state.attempt_count == 0
    assert state.success_count == 0
    assert state.failure_count == 0
    assert state.consecutive_failures == 0

    assert state.last_attempt_at is None
    assert state.last_success_at is None
    assert state.last_failure_at is None

    assert state.current_generation is None
    assert state.current_evaluation_time is None
    assert state.current_generated_at is None
    assert state.last_execution_duration_seconds is None


def test_active_operational_state():

    state = make_status(
        running=True,
        refresh_in_progress=False,
        attempt_count=1,
        success_count=1,
        current_generation=1,
        current_evaluation_time=END,
        current_generated_at=GENERATED_AT,
        last_attempt_at=END,
        last_success_at=GENERATED_AT,
        last_execution_duration_seconds=0.24,
    )

    assert state.running
    assert state.success_count == 1
    assert state.current_generation == 1
    assert state.current_evaluation_time == END

    assert (
        state.last_execution_duration_seconds
        == 0.24
    )


def test_failed_refresh_operational_state():

    state = make_status(
        running=True,
        attempt_count=3,
        success_count=1,
        failure_count=2,
        consecutive_failures=2,
        current_generation=1,
        current_evaluation_time=END,
        current_generated_at=GENERATED_AT,
        last_success_at=GENERATED_AT,
        last_failure_at=(
            GENERATED_AT + timedelta(seconds=120)
        ),
    )

    assert state.running
    assert state.failure_count == 2
    assert state.consecutive_failures == 2

    # Failed refreshes do not imply the absence
    # of a previously published snapshot.

    assert state.current_generation == 1


@pytest.mark.parametrize(
    "field",
    [
        "attempt_count",
        "success_count",
        "failure_count",
        "consecutive_failures",
    ],
)
def test_negative_operational_counter_rejected(field):

    with pytest.raises(ValidationError):

        make_status(**{field: -1})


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
def test_invalid_refresh_interval_rejected(interval):

    with pytest.raises(ValidationError):

        make_status(
            refresh_interval_seconds=interval,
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

    with pytest.raises(ValidationError):

        make_status(
            last_execution_duration_seconds=duration,
        )


def test_zero_execution_duration_allowed():

    state = make_status(
        last_execution_duration_seconds=0,
    )

    assert state.last_execution_duration_seconds == 0


@pytest.mark.parametrize("generation", [0, -1])
def test_invalid_current_generation_rejected(generation):

    with pytest.raises(ValidationError):

        make_status(
            current_generation=generation,
        )


@pytest.mark.parametrize(
    "field",
    [
        "last_attempt_at",
        "last_success_at",
        "last_failure_at",
        "current_evaluation_time",
        "current_generated_at",
    ],
)
def test_naive_operational_timestamp_rejected(field):

    with pytest.raises(ValidationError):

        make_status(
            **{
                field: END.replace(tzinfo=None),
            }
        )


def test_operational_schema_version_rejected():

    with pytest.raises(ValidationError):

        make_status(schema_version="2.0")


def test_internal_exception_field_excluded():

    state = make_status()

    assert "last_error" not in state.model_dump()

    assert "last_error" not in (
        AnalysisStatusResponse.model_json_schema()
        ["properties"]
    )


def test_operational_response_round_trip():

    original = make_status(
        running=True,
        refresh_interval_seconds=60,
        attempt_count=1,
        success_count=1,
        current_generation=1,
        last_success_at=GENERATED_AT,
        current_generated_at=GENERATED_AT,
    )

    restored = (
        AnalysisStatusResponse.model_validate_json(
            original.model_dump_json()
        )
    )

    assert restored == original
