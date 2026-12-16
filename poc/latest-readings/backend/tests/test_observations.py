"""
Picard Weather - Observation Contract Verification

Role
----
Verify the internal observation and retrieval contracts.

Verification Requirements
-------------------------
- Support normalized measurement representation.
- Support unrestricted and filtered retrieval queries.
- Support optional baseline retrieval.
- Reject invalid temporal ranges.
- Reject timezone-naive query timestamps.
- Preserve contract immutability.

Constraints
-----------
Tests shall be deterministic and independent of the
production acquisition archive.

Scope Boundaries
----------------
These tests verify contract construction and validation.

Provider-specific behavior, including filtering,
deduplication, chronological ordering and baseline
retrieval, is verified separately.

POC Limitations
---------------
Observation-level semantic validation remains the
responsibility of provider implementations.
"""

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest

from observations import Observation, ObservationQuery


START = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

END = START + timedelta(hours=1)


def test_observation_construction():

    observation = Observation(
        sensor_id="WS02",
        measurement_id="temperature",
        value=65.2,
        unit="F",
        observed_at=START,
    )

    assert observation.sensor_id == "WS02"
    assert observation.measurement_id == "temperature"
    assert observation.value == 65.2
    assert observation.unit == "F"
    assert observation.observed_at == START


@pytest.mark.parametrize(
    "value",
    [True, 42, 65.2, "example"],
)
def test_supported_observation_values(value):

    observation = Observation(
        sensor_id="WS02",
        measurement_id="example",
        value=value,
        unit="",
        observed_at=START,
    )

    assert observation.value == value
    assert type(observation.value) is type(value)


def test_observation_immutability():

    observation = Observation(
        sensor_id="WS02",
        measurement_id="temperature",
        value=65.2,
        unit="F",
        observed_at=START,
    )

    with pytest.raises(FrozenInstanceError):
        observation.value = 70.0


def test_unrestricted_query():

    query = ObservationQuery(
        start=START,
        end=END,
    )

    assert query.start == START
    assert query.end == END
    assert query.sensor_ids is None
    assert query.measurement_ids is None
    assert query.include_baseline is False


def test_filtered_query():

    query = ObservationQuery(
        start=START,
        end=END,
        sensor_ids=frozenset({"WS02"}),
        measurement_ids=frozenset({"temperature"}),
        include_baseline=True,
    )

    assert query.sensor_ids == frozenset({"WS02"})
    assert query.measurement_ids == frozenset({
        "temperature",
    })
    assert query.include_baseline is True


def test_empty_filters_preserved():

    query = ObservationQuery(
        start=START,
        end=END,
        sensor_ids=frozenset(),
        measurement_ids=frozenset(),
    )

    # Empty filters are semantically different from
    # unrestricted filters represented by None.

    assert query.sensor_ids == frozenset()
    assert query.measurement_ids == frozenset()


@pytest.mark.parametrize(
    "end",
    [START, START - timedelta(seconds=1)],
)
def test_invalid_temporal_range(end):

    with pytest.raises(ValueError):
        ObservationQuery(
            start=START,
            end=end,
        )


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
        ObservationQuery(
            start=start,
            end=end,
        )


def test_timezone_aware_non_utc_query():

    offset = timezone(timedelta(hours=-5))

    query = ObservationQuery(
        start=START.astimezone(offset),
        end=END.astimezone(offset),
    )

    assert query.start == START
    assert query.end == END


def test_query_immutability():

    query = ObservationQuery(
        start=START,
        end=END,
    )

    with pytest.raises(FrozenInstanceError):
        query.include_baseline = True
