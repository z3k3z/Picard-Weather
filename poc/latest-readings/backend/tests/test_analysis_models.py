"""
Picard Weather - Analytical Contract Verification

Role
----
Verify the common internal analytical request and result
contracts independently of analytical implementations.

Verification Requirements
-------------------------
- Support analytical query construction.
- Reject invalid query time ranges.
- Reject timezone-naive query timestamps.
- Preserve analytical result context.
- Support all defined analytical statuses.
- Distinguish unavailable values from numerical zero.
- Support optional observation timestamps.
- Preserve contract immutability.

Semantics
---------
Analytical values represent derived information rather
than original sensor observations.

Result status and result value are independent attributes.

A null result value represents an unavailable value,
not a numerical zero.

Observation timestamps are optional because not all
analytical results correspond to individual observations.

Constraints
-----------
Tests shall use deterministic synthetic data.

No production archive, acquisition service or system
clock dependency is permitted.

Scope Boundaries
----------------
These tests verify contract construction and validation.

Algorithm-specific validity, observation sufficiency
and temporal behavior are verified separately.

POC Limitations
---------------
AnalysisResult does not currently enforce all semantic
invariants at construction time.

Result consistency remains the responsibility of
analytical implementations.

Migration Considerations
------------------------
Formal analytical contracts may introduce additional
validation, coverage indicators, quality metadata,
algorithm versioning and provenance requirements.
"""

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest

from analysis_models import (
    AnalysisQuery,
    AnalysisResult,
    AnalysisStatus,
)


START = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

END = START + timedelta(hours=1)

CALCULATED_AT = END + timedelta(seconds=1)


def make_query(**overrides):
    """Construct a deterministic analytical query."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "analysis_id": "minimum",
        "start": START,
        "end": END,
    }

    fields.update(overrides)

    return AnalysisQuery(**fields)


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
        "calculated_at": CALCULATED_AT,
        "observation_count": 100,
        "status": AnalysisStatus.VALID,
    }

    fields.update(overrides)

    return AnalysisResult(**fields)


def test_query_construction():

    query = make_query()

    assert query.sensor_id == "WS02"
    assert query.measurement_id == "temperature"
    assert query.analysis_id == "minimum"
    assert query.start == START
    assert query.end == END


@pytest.mark.parametrize(
    "end",
    [
        START,
        START - timedelta(seconds=1),
    ],
)
def test_invalid_query_range(end):

    with pytest.raises(ValueError):
        make_query(end=end)


@pytest.mark.parametrize(
    "start,end",
    [
        (START.replace(tzinfo=None), END),
        (START, END.replace(tzinfo=None)),
        (
            START.replace(tzinfo=None),
            END.replace(tzinfo=None),
        ),
    ],
)
def test_timezone_naive_query_rejected(start, end):

    with pytest.raises(ValueError):
        make_query(start=start, end=end)


def test_timezone_aware_non_utc_query():

    offset = timezone(timedelta(hours=-5))

    query = make_query(
        start=START.astimezone(offset),
        end=END.astimezone(offset),
    )

    assert query.start == START
    assert query.end == END


def test_query_immutability():

    query = make_query()

    with pytest.raises(FrozenInstanceError):
        query.analysis_id = "maximum"


def test_result_construction():

    result = make_result()

    assert result.sensor_id == "WS02"
    assert result.measurement_id == "temperature"
    assert result.analysis_id == "minimum"
    assert result.value == 60.5
    assert result.unit == "F"
    assert result.window_start == START
    assert result.window_end == END
    assert result.calculated_at == CALCULATED_AT
    assert result.observation_count == 100
    assert result.status == AnalysisStatus.VALID


def test_result_observation_context():

    first = START + timedelta(seconds=10)
    last = END - timedelta(seconds=20)
    minimum_at = START + timedelta(minutes=15)

    result = make_result(
        first_observed_at=first,
        last_observed_at=last,
        result_observed_at=minimum_at,
    )

    assert result.first_observed_at == first
    assert result.last_observed_at == last
    assert result.result_observed_at == minimum_at


def test_optional_observation_timestamps():

    result = make_result()

    assert result.first_observed_at is None
    assert result.last_observed_at is None
    assert result.result_observed_at is None


@pytest.mark.parametrize(
    "status,expected",
    [
        (AnalysisStatus.VALID, "valid"),
        (
            AnalysisStatus.INSUFFICIENT_DATA,
            "insufficient_data",
        ),
        (AnalysisStatus.STALE_DATA, "stale_data"),
        (
            AnalysisStatus.NOT_APPLICABLE,
            "not_applicable",
        ),
        (AnalysisStatus.INVALID_DATA, "invalid_data"),
    ],
)
def test_status_identifiers(status, expected):

    assert status.value == expected
    assert str(status) == expected


@pytest.mark.parametrize(
    "value",
    [
        True,
        42,
        60.5,
        "stable",
        None,
    ],
)
def test_supported_result_values(value):

    result = make_result(value=value)

    assert result.value == value
    assert type(result.value) is type(value)


def test_zero_is_not_unavailable():

    zero = make_result(
        analysis_id="received_transmission_count",
        value=0,
        unit="count",
        observation_count=0,
        status=AnalysisStatus.VALID,
    )

    unavailable = make_result(
        analysis_id="minimum",
        value=None,
        observation_count=0,
        status=AnalysisStatus.INSUFFICIENT_DATA,
    )

    assert zero.value == 0
    assert zero.value is not None
    assert zero.status == AnalysisStatus.VALID

    assert unavailable.value is None
    assert unavailable.status == (
        AnalysisStatus.INSUFFICIENT_DATA
    )


def test_result_immutability():

    result = make_result()

    with pytest.raises(FrozenInstanceError):
        result.value = 70.0
