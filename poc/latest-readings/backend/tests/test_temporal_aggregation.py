"""
Verify temporal aggregation semantics, boundary behavior,
missing data handling and measurement series isolation.
"""

from datetime import datetime, timedelta, timezone

import pytest

from observations import Observation

from temporal_aggregation import (
    AggregationWindow,
    SeriesDefinition,
    aggregate_observations,
)


START = datetime(
    2026, 12, 20, 12, 0,
    tzinfo=timezone.utc,
)

OUTDOOR = SeriesDefinition(
    "WS02", "temperature", "F"
)

GREENHOUSE = SeriesDefinition(
    "WS04", "temperature", "F"
)

HUMIDITY = SeriesDefinition(
    "WS02", "humidity", "%"
)


def window(minutes=3, interval_seconds=60):
    return AggregationWindow(
        start=START,
        end=START + timedelta(minutes=minutes),
        interval_seconds=interval_seconds,
    )


def observation(seconds, value, definition=OUTDOOR):
    return Observation(
        sensor_id=definition.sensor_id,
        measurement_id=definition.measurement_id,
        value=value,
        unit=definition.unit,
        observed_at=START + timedelta(seconds=seconds),
    )


def summarize(series):
    return [
        (bucket.mean, bucket.sample_count)
        for bucket in series.buckets
    ]


def test_arithmetic_mean():

    result, = aggregate_observations(
        [
            observation(0, 60),
            observation(15, 62),
            observation(59, 64),
        ],
        [OUTDOOR],
        window(),
    )

    assert result.buckets[0].mean == 62.0
    assert result.buckets[0].sample_count == 3


def test_single_and_empty_intervals():

    result, = aggregate_observations(
        [observation(65, 72.5)],
        [OUTDOOR],
        window(),
    )

    assert summarize(result) == [
        (None, 0),
        (72.5, 1),
        (None, 0),
    ]


def test_completely_missing_series():

    result, = aggregate_observations(
        [],
        [OUTDOOR],
        window(),
    )

    assert summarize(result) == [
        (None, 0),
        (None, 0),
        (None, 0),
    ]


def test_exact_interval_boundaries():

    result, = aggregate_observations(
        [
            observation(0, 60),
            observation(59.999999, 62),
            observation(60, 64),
            observation(120, 66),
            observation(179.999999, 68),
        ],
        [OUTDOOR],
        window(),
    )

    assert summarize(result) == [
        (61.0, 2),
        (64.0, 1),
        (67.0, 2),
    ]


def test_window_exclusion():

    result, = aggregate_observations(
        [
            observation(-1, 999),
            observation(0, 60),
            observation(179, 70),
            observation(180, 999),
        ],
        [OUTDOOR],
        window(),
    )

    assert summarize(result) == [
        (60.0, 1),
        (None, 0),
        (70.0, 1),
    ]


def test_sensor_isolation():

    outdoor, greenhouse = aggregate_observations(
        [
            observation(10, 60, OUTDOOR),
            observation(20, 80, GREENHOUSE),
        ],
        [OUTDOOR, GREENHOUSE],
        window(),
    )

    assert outdoor.buckets[0].mean == 60
    assert greenhouse.buckets[0].mean == 80


def test_measurement_isolation():

    temperature, humidity = aggregate_observations(
        [
            observation(10, 60, OUTDOOR),
            observation(20, 85, HUMIDITY),
        ],
        [OUTDOOR, HUMIDITY],
        window(),
    )

    assert temperature.buckets[0].mean == 60
    assert humidity.buckets[0].mean == 85


def test_unselected_series_excluded():

    result, = aggregate_observations(
        [
            observation(10, 60, OUTDOOR),
            observation(20, 999, GREENHOUSE),
            observation(30, 999, HUMIDITY),
        ],
        [OUTDOOR],
        window(),
    )

    assert result.buckets[0].mean == 60
    assert result.buckets[0].sample_count == 1


def test_common_temporal_boundaries():

    results = aggregate_observations(
        [],
        [OUTDOOR, GREENHOUSE, HUMIDITY],
        window(),
    )

    expected = [
        START + timedelta(minutes=index)
        for index in range(3)
    ]

    for series in results:
        assert [
            bucket.start
            for bucket in series.buckets
        ] == expected


def test_series_definition_order():

    results = aggregate_observations(
        [],
        [GREENHOUSE, HUMIDITY, OUTDOOR],
        window(),
    )

    assert [
        series.definition
        for series in results
    ] == [
        GREENHOUSE,
        HUMIDITY,
        OUTDOOR,
    ]


def test_variant_interval_duration():

    result, = aggregate_observations(
        [
            observation(0, 60),
            observation(30, 70),
            observation(60, 80),
        ],
        [OUTDOOR],
        window(minutes=1, interval_seconds=30),
    )

    assert summarize(result) == [
        (60.0, 1),
        (70.0, 1),
    ]


def test_eight_hour_cardinality():

    results = aggregate_observations(
        [],
        [OUTDOOR, GREENHOUSE, HUMIDITY],
        window(minutes=480),
    )

    assert all(
        len(series.buckets) == 480
        for series in results
    )


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        "60",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_numeric_values_excluded(value):

    result, = aggregate_observations(
        [
            observation(0, 60),
            observation(10, value),
        ],
        [OUTDOOR],
        window(),
    )

    assert result.buckets[0].mean == 60
    assert result.buckets[0].sample_count == 1


def test_incompatible_units_rejected():

    incompatible = SeriesDefinition(
        "WS02", "temperature", "C"
    )

    with pytest.raises(ValueError, match="unit"):
        aggregate_observations(
            [observation(0, 20, incompatible)],
            [OUTDOOR],
            window(),
        )


def test_duplicate_definitions_rejected():

    with pytest.raises(ValueError, match="Duplicate"):
        aggregate_observations(
            [],
            [OUTDOOR, OUTDOOR],
            window(),
        )


@pytest.mark.parametrize(
    "interval_seconds",
    [0, -60, 1.5, True],
)
def test_invalid_interval_duration(interval_seconds):

    with pytest.raises(ValueError):
        window(interval_seconds=interval_seconds)


def test_incomplete_interval_rejected():

    with pytest.raises(ValueError):
        AggregationWindow(
            start=START,
            end=START + timedelta(seconds=61),
            interval_seconds=60,
        )


def test_reversed_window_rejected():

    with pytest.raises(ValueError):
        AggregationWindow(
            start=START,
            end=START - timedelta(minutes=1),
            interval_seconds=60,
        )


def test_naive_window_rejected():

    with pytest.raises(ValueError):
        AggregationWindow(
            start=START.replace(tzinfo=None),
            end=START + timedelta(minutes=1),
            interval_seconds=60,
        )


def test_naive_observation_rejected():

    invalid = Observation(
        sensor_id="WS02",
        measurement_id="temperature",
        value=60,
        unit="F",
        observed_at=START.replace(tzinfo=None),
    )

    with pytest.raises(ValueError):
        aggregate_observations(
            [invalid],
            [OUTDOOR],
            window(),
        )


def test_utc_normalization():

    eastern = timezone(timedelta(hours=-5))

    result = AggregationWindow(
        start=START.astimezone(eastern),
        end=(
            START + timedelta(minutes=3)
        ).astimezone(eastern),
        interval_seconds=60,
    )

    assert result.start == START
    assert result.start.tzinfo == timezone.utc
    assert result.bucket_count == 3


def test_unordered_input():

    result, = aggregate_observations(
        [
            observation(120, 70),
            observation(30, 62),
            observation(10, 60),
        ],
        [OUTDOOR],
        window(),
    )

    assert summarize(result) == [
        (61.0, 2),
        (None, 0),
        (70.0, 1),
    ]
