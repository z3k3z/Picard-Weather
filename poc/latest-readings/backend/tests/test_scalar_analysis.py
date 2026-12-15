"""
Picard Weather - Scalar Analysis Verification

Role
----
Verify scalar minimum and maximum analytical operations
against their documented functional and semantic requirements.

Verification Requirements
-------------------------
- Correctly identify observed minimum and maximum values.
- Preserve original extrema timestamps.
- Select the earliest occurrence of equal extrema.
- Enforce temporal and measurement identity boundaries.
- Exclude unsupported measurement values.
- Reject inconsistent contributing measurement units.
- Preserve analytical result context.
- Communicate result validity and availability.
- Support sparse and incomplete observation histories.

Semantics
---------
Scalar extrema represent extrema among actual received
observations, not necessarily the absolute physical
extrema occurring during the requested interval.

Incomplete reception does not invalidate an observed
minimum or maximum.

A single valid observation is sufficient to establish
both an observed minimum and an observed maximum.

Constraints
-----------
All observations and calculation timestamps are synthetic
and deterministic.

Tests do not depend on acquisition, persistence,
current weather conditions or the system clock.

Input observations are assumed to have been normalized
and deduplicated by the observation provider.

Scope Boundaries
----------------
These tests do not verify retrieval, unit conversion,
measurement category assignment or data presentation.

POC Limitations
---------------
Formal observation coverage and quality indicators
are not yet part of the analytical result contract.

Migration Considerations
------------------------
Scalar extrema semantics should remain consistent when
analytical processing migrates to working archive and
historical archive implementations.

Future aggregate records must preserve original extrema
and their occurrence timestamps.
"""

from datetime import datetime, timedelta, timezone

import pytest

from analysis_models import (
    AnalysisQuery,
    AnalysisStatus,
)
from observations import Observation
from scalar_analysis import analyze_scalar


START = datetime(
    2026, 12, 15, 0, 0,
    tzinfo=timezone.utc,
)

END = START + timedelta(hours=24)

CALCULATED_AT = END + timedelta(seconds=1)


def make_observation(value, offset_seconds, **overrides):
    """Construct a deterministic scalar observation."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "value": value,
        "unit": "F",
        "observed_at": (
            START + timedelta(seconds=offset_seconds)
        ),
    }

    fields.update(overrides)

    return Observation(**fields)


def make_query(operation="minimum", **overrides):
    """Construct a deterministic scalar analysis query."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "analysis_id": operation,
        "start": START,
        "end": END,
    }

    fields.update(overrides)

    return AnalysisQuery(**fields)


def analyze(operation, observations, **query_overrides):
    """Execute scalar analysis with a fixed calculation time."""

    return analyze_scalar(
        make_query(operation, **query_overrides),
        observations,
        calculated_at=CALCULATED_AT,
    )


@pytest.mark.parametrize(
    "operation,expected,offset",
    [
        ("minimum", 60.5, 120),
        ("maximum", 72.4, 180),
    ],
)
def test_extrema(operation, expected, offset):

    observations = [
        make_observation(65.0, 60),
        make_observation(60.5, 120),
        make_observation(72.4, 180),
        make_observation(68.0, 240),
    ]

    result = analyze(operation, observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == expected
    assert result.unit == "F"

    assert result.result_observed_at == (
        START + timedelta(seconds=offset)
    )

    assert result.observation_count == 4


@pytest.mark.parametrize(
    "operation,values,expected",
    [
        ("minimum", [60, 65, 60], 60),
        ("maximum", [70, 65, 70], 70),
    ],
)
def test_equal_extrema_select_earliest(
    operation, values, expected
):

    # Supply observations out of chronological order.

    observations = [
        make_observation(values[2], 180),
        make_observation(values[1], 120),
        make_observation(values[0], 60),
    ]

    result = analyze(operation, observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == expected

    assert result.result_observed_at == (
        START + timedelta(seconds=60)
    )


@pytest.mark.parametrize(
    "operation,expected",
    [
        ("minimum", 60),
        ("maximum", 70),
    ],
)
def test_temporal_boundaries(operation, expected):

    observations = [
        make_observation(-100, -1),
        make_observation(60, 0),
        make_observation(65, 3600),
        make_observation(70, 86399),
        make_observation(150, 86400),
        make_observation(200, 86401),
    ]

    result = analyze(operation, observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == expected
    assert result.observation_count == 3

    assert result.first_observed_at == START

    assert result.last_observed_at == (
        END - timedelta(seconds=1)
    )


def test_identity_filtering():

    observations = [
        make_observation(65, 60),
        make_observation(
            10,
            120,
            sensor_id="WS04",
        ),
        make_observation(
            5,
            180,
            measurement_id="humidity",
            unit="%",
        ),
    ]

    result = analyze("minimum", observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == 65
    assert result.observation_count == 1


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        "65.0",
        "invalid",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_unsupported_values_excluded(value):

    observations = [
        make_observation(value, 60),
        make_observation(65.2, 120),
    ]

    result = analyze("minimum", observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == 65.2
    assert result.observation_count == 1


def test_inconsistent_units():

    observations = [
        make_observation(65, 60),
        make_observation(20, 120, unit="C"),
    ]

    result = analyze("minimum", observations)

    assert result.status == AnalysisStatus.INVALID_DATA
    assert result.value is None
    assert result.result_observed_at is None


@pytest.mark.parametrize(
    "operation",
    ["minimum", "maximum"],
)
def test_single_observation(operation):

    observation = make_observation(65.2, 60)

    result = analyze(operation, [observation])

    assert result.status == AnalysisStatus.VALID
    assert result.value == 65.2
    assert result.observation_count == 1

    assert result.first_observed_at == observation.observed_at
    assert result.last_observed_at == observation.observed_at
    assert result.result_observed_at == observation.observed_at


def test_sparse_observation_history():

    # A substantial reception gap does not invalidate
    # extrema established by the observations received.

    observations = [
        make_observation(60, 3600),
        make_observation(75, 36000),
    ]

    result = analyze("maximum", observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == 75
    assert result.observation_count == 2


def test_empty_observation_history():

    result = analyze("minimum", [])

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None
    assert result.observation_count == 0

    assert result.first_observed_at is None
    assert result.last_observed_at is None
    assert result.result_observed_at is None


def test_no_usable_observations():

    observations = [
        make_observation(True, 60),
        make_observation("invalid", 120),
        make_observation(float("nan"), 180),
        make_observation(65, -1),
    ]

    result = analyze("maximum", observations)

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None
    assert result.observation_count == 0


def test_unsupported_operation():

    observations = [
        make_observation(65, 60),
    ]

    result = analyze("average", observations)

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


def test_zero_is_valid_extremum():

    observations = [
        make_observation(0, 60),
        make_observation(5, 120),
    ]

    result = analyze("minimum", observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == 0
    assert result.value is not None


def test_negative_values():

    observations = [
        make_observation(-10, 60),
        make_observation(-5, 120),
    ]

    minimum = analyze("minimum", observations)
    maximum = analyze("maximum", observations)

    assert minimum.value == -10
    assert maximum.value == -5

    assert minimum.status == AnalysisStatus.VALID
    assert maximum.status == AnalysisStatus.VALID


def test_result_context():

    observations = [
        make_observation(65, 60),
        make_observation(60, 120),
        make_observation(70, 180),
    ]

    result = analyze("minimum", observations)

    assert result.sensor_id == "WS02"
    assert result.measurement_id == "temperature"
    assert result.analysis_id == "minimum"

    assert result.window_start == START
    assert result.window_end == END
    assert result.calculated_at == CALCULATED_AT

    assert result.observation_count == 3
    assert result.first_observed_at == observations[0].observed_at
    assert result.last_observed_at == observations[2].observed_at
    assert result.result_observed_at == observations[1].observed_at


def test_naive_calculation_timestamp_rejected():

    with pytest.raises(ValueError):

        analyze_scalar(
            make_query(),
            [make_observation(65, 60)],
            calculated_at=CALCULATED_AT.replace(
                tzinfo=None
            ),
        )


def test_calculation_timestamp_normalization():

    offset = timezone(timedelta(hours=-5))

    result = analyze_scalar(
        make_query(),
        [make_observation(65, 60)],
        calculated_at=CALCULATED_AT.astimezone(offset),
    )

    assert result.calculated_at == CALCULATED_AT
    assert result.calculated_at.tzinfo == timezone.utc
