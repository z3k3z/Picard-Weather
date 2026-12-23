from datetime import date, datetime, timedelta, timezone

import pytest

from daily_rainfall import (
    DEFAULT_TIME_ZONE,
    DERIVED_MEASUREMENT_ID,
    derive_daily_rainfall,
    local_midnight,
    retrieve_daily_rainfall,
    LatestDailyRainfall
)

from observations import Observation

from temporal_aggregation import (
    AggregationWindow,
    SeriesDefinition,
    aggregate_observations,
)

def aggregate_rainfall(
    observations,
    start,
    end,
):

    window = AggregationWindow(
        start=start,
        end=end,
        interval_seconds=60,
    )

    derived = derive_daily_rainfall(
        observations,
        start,
        end,
    )

    definition = SeriesDefinition(
        sensor_id="WS02",
        measurement_id="rainfall_today",
        unit="in",
    )

    result = aggregate_observations(
        derived,
        [definition],
        window,
    )

    return result[0].buckets


def test_rainfall_interval_arithmetic_mean():

    observations = [
        counter("2026-12-23T04:59:57Z", 12.54),
        counter("2026-12-23T15:15:03Z", 12.60),
        counter("2026-12-23T15:15:22Z", 12.61),
        counter("2026-12-23T15:15:41Z", 12.63),
    ]

    buckets = aggregate_rainfall(
        observations,
        timestamp("2026-12-23T15:15:00Z"),
        timestamp("2026-12-23T15:16:00Z"),
    )

    assert len(buckets) == 1

    assert buckets[0].mean == pytest.approx(
        (0.06 + 0.07 + 0.09) / 3
    )

    assert buckets[0].sample_count == 3


def test_rainfall_aggregation_preserves_empty_intervals():

    observations = [
        counter("2026-12-23T04:59:57Z", 12.54),
        counter("2026-12-23T15:15:03Z", 12.60),
        counter("2026-12-23T15:17:03Z", 12.63),
    ]

    buckets = aggregate_rainfall(
        observations,
        timestamp("2026-12-23T15:15:00Z"),
        timestamp("2026-12-23T15:18:00Z"),
    )

    assert len(buckets) == 3

    assert buckets[0].mean == pytest.approx(0.06)

    assert buckets[1].mean is None

    assert buckets[1].sample_count == 0

    assert buckets[2].mean == pytest.approx(0.09)


def test_rainfall_aggregation_across_midnight():

    observations = [
        counter("2026-12-22T04:59:00Z", 12.00),
        counter("2026-12-23T04:59:10Z", 12.80),
        counter("2026-12-23T04:59:40Z", 12.81),
        counter("2026-12-23T05:00:10Z", 12.81),
        counter("2026-12-23T05:00:40Z", 12.83),
    ]

    buckets = aggregate_rainfall(
        observations,
        timestamp("2026-12-23T04:59:00Z"),
        timestamp("2026-12-23T05:01:00Z"),
    )

    assert len(buckets) == 2

    assert buckets[0].mean == pytest.approx(0.805)

    assert buckets[0].sample_count == 2

    assert buckets[1].mean == pytest.approx(0.01)

    assert buckets[1].sample_count == 2


def test_rainfall_aggregation_without_baseline():

    observations = [
        counter("2026-12-23T15:15:03Z", 12.60),
    ]

    buckets = aggregate_rainfall(
        observations,
        timestamp("2026-12-23T15:15:00Z"),
        timestamp("2026-12-23T15:18:00Z"),
    )

    assert len(buckets) == 3

    assert all(
        bucket.mean is None
        and bucket.sample_count == 0
        for bucket in buckets
    )

UTC = timezone.utc


def timestamp(value: str) -> datetime:

    return datetime.fromisoformat(value).astimezone(UTC)


START = timestamp("2026-12-23T05:00:00Z")
END = timestamp("2026-12-24T05:00:00Z")


def counter(
    observed_at: str,
    value,
    sensor_id: str = "WS02",
    unit: str = "in",
    measurement_id: str = "rain_counter",
) -> Observation:

    return Observation(
        sensor_id=sensor_id,
        measurement_id=measurement_id,
        value=value,
        unit=unit,
        observed_at=timestamp(observed_at),
    )


def derive(*observations):

    return derive_daily_rainfall(
        observations,
        START,
        END,
    )


def test_daily_accumulation():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T05:00:34Z", 12.83),
        counter("2026-12-23T19:14:56Z", 13.92),
    )

    assert [item.value for item in result] == [
        0.02,
        1.11,
    ]


def test_unchanged_counter_is_valid_zero():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T05:00:34Z", 12.81),
    )

    assert len(result) == 1
    assert result[0].value == 0.0


def test_latest_previous_day_baseline_selected():

    result = derive(
        counter("2026-12-23T02:00:00Z", 12.70),
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 12.91),
    )

    assert result[0].value == 0.10


def test_missing_baseline():

    result = derive(
        counter("2026-12-23T06:00:00Z", 12.91),
    )

    assert result == []


def test_older_calendar_day_is_not_a_baseline():

    result = derive(
        counter("2026-12-22T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 12.91),
    )

    assert result == []


def test_baseline_without_current_observations():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
    )

    assert result == []


def test_negative_accumulation_excluded():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 0.10),
    )

    assert result == []


def test_long_reception_gap_accepted():

    result = derive(
        counter("2026-12-22T12:00:00Z", 12.81),
        counter("2026-12-23T19:00:00Z", 13.92),
    )

    assert len(result) == 1
    assert result[0].value == 1.11


def test_sensor_baselines_are_independent():

    result = derive(
        counter("2026-12-23T04:59:00Z", 12.81, "WS02"),
        counter("2026-12-23T04:59:00Z", 4.00, "WS03"),
        counter("2026-12-23T06:00:00Z", 13.00, "WS02"),
        counter("2026-12-23T06:00:00Z", 4.25, "WS03"),
    )

    assert {
        item.sensor_id: item.value
        for item in result
    } == {
        "WS02": 0.19,
        "WS03": 0.25,
    }


def test_baseline_not_shared_between_sensors():

    result = derive(
        counter("2026-12-23T04:59:00Z", 12.81, "WS02"),
        counter("2026-12-23T06:00:00Z", 4.25, "WS03"),
    )

    assert result == []


def test_half_open_temporal_boundaries():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T05:00:00Z", 12.82),
        counter("2026-12-24T04:59:59Z", 13.00),
        counter("2026-12-24T05:00:00Z", 13.01),
    )

    assert len(result) == 2

    assert result[0].observed_at == START

    assert result[-1].observed_at < END


def test_derived_observation_metadata():

    source = counter(
        "2026-12-23T06:00:00Z",
        13.00,
    )

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        source,
    )

    derived = result[0]

    assert derived.sensor_id == source.sensor_id

    assert derived.measurement_id == DERIVED_MEASUREMENT_ID

    assert derived.unit == "in"

    assert derived.observed_at == source.observed_at


def test_chronological_output_from_unsorted_input():

    result = derive(
        counter("2026-12-23T19:00:00Z", 13.92),
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 12.91),
    )

    assert [item.value for item in result] == [
        0.10,
        1.11,
    ]


@pytest.mark.parametrize(
    "invalid_value",
    [
        True,
        False,
        "12.81",
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_counter_value(invalid_value):

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", invalid_value),
    )

    assert result == []


def test_invalid_latest_baseline_uses_latest_valid():

    result = derive(
        counter("2026-12-23T04:58:00Z", 12.81),
        counter("2026-12-23T04:59:57Z", -1),
        counter("2026-12-23T06:00:00Z", 13.00),
    )

    assert result[0].value == 0.19


def test_incompatible_unit_excluded():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 13.00, unit="mm"),
    )

    assert result == []


def test_other_measurement_excluded():

    result = derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        counter(
            "2026-12-23T06:00:00Z",
            65.0,
            measurement_id="temperature",
        ),
    )

    assert result == []


def test_accumulation_resets_across_midnight():

    observations = [
        counter("2026-12-22T04:59:00Z", 12.00),
        counter("2026-12-23T04:58:00Z", 12.80),
        counter("2026-12-23T04:59:00Z", 12.81),
        counter("2026-12-23T05:01:00Z", 12.83),
        counter("2026-12-23T05:02:00Z", 12.85),
    ]

    result = derive_daily_rainfall(
        observations,
        timestamp("2026-12-23T04:58:00Z"),
        timestamp("2026-12-23T05:03:00Z"),
    )

    assert [item.value for item in result] == [
        0.80,
        0.81,
        0.02,
        0.04,
    ]


def test_missing_baseline_after_midnight():

    observations = [
        counter("2026-12-22T04:59:00Z", 12.00),
        counter("2026-12-23T05:01:00Z", 12.83),
    ]

    result = derive_daily_rainfall(
        observations,
        timestamp("2026-12-23T04:58:00Z"),
        timestamp("2026-12-23T05:03:00Z"),
    )

    assert result == []


def test_spring_daylight_saving_boundary():

    start = local_midnight(
        date(2026, 3, 8),
        DEFAULT_TIME_ZONE,
    )

    end = local_midnight(
        date(2026, 3, 9),
        DEFAULT_TIME_ZONE,
    )

    assert end - start == timedelta(hours=23)


def test_autumn_daylight_saving_boundary():

    start = local_midnight(
        date(2026, 11, 1),
        DEFAULT_TIME_ZONE,
    )

    end = local_midnight(
        date(2026, 11, 2),
        DEFAULT_TIME_ZONE,
    )

    assert end - start == timedelta(hours=25)


def test_timezone_naive_window_rejected():

    with pytest.raises(ValueError):
        derive_daily_rainfall(
            [],
            START.replace(tzinfo=None),
            END,
        )


def test_invalid_window_rejected():

    with pytest.raises(ValueError):
        derive_daily_rainfall(
            [],
            END,
            START,
        )


def test_timezone_naive_observation_rejected():

    observation = Observation(
        sensor_id="WS02",
        measurement_id="rain_counter",
        value=12.81,
        unit="in",
        observed_at=START.replace(tzinfo=None),
    )

    with pytest.raises(ValueError):
        derive(observation)


class RecordingProvider:

    def __init__(self, observations):

        self.observations = observations
        self.queries = []

    def retrieve(self, query):

        self.queries.append(query)

        return [
            item
            for item in self.observations
            if query.start <= item.observed_at < query.end
            and (
                query.sensor_ids is None
                or item.sensor_id in query.sensor_ids
            )
            and (
                query.measurement_ids is None
                or item.measurement_id in query.measurement_ids
            )
        ]


def test_retrieval_includes_previous_local_day():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-23T06:00:00Z", 13.00),
    ])

    result = retrieve_daily_rainfall(
        provider,
        START,
        END,
        sensor_ids=frozenset({"WS02"}),
    )

    assert len(provider.queries) == 1

    query = provider.queries[0]

    assert query.start == timestamp(
        "2026-12-22T05:00:00Z"
    )

    assert query.end == END

    assert query.sensor_ids == frozenset({"WS02"})

    assert query.measurement_ids == frozenset({
        "rain_counter"
    })

    assert result[0].value == 0.19


def test_retrieval_for_window_crossing_midnight():

    provider = RecordingProvider([
        counter("2026-12-22T04:59:00Z", 12.00),
        counter("2026-12-23T04:59:00Z", 12.81),
        counter("2026-12-23T05:01:00Z", 12.83),
    ])

    result = retrieve_daily_rainfall(
        provider,
        timestamp("2026-12-23T04:58:00Z"),
        timestamp("2026-12-23T05:03:00Z"),
    )

    query = provider.queries[0]

    assert query.start == timestamp(
        "2026-12-21T05:00:00Z"
    )

    assert [item.value for item in result] == [
        0.81,
        0.02,
    ]

def test_latest_rainfall_reuses_baseline():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
    ])

    rainfall = LatestDailyRainfall(provider)

    now = timestamp("2026-12-23T19:00:00Z")

    first = rainfall.derive(
        counter("2026-12-23T18:00:00Z", 13.00),
        now,
    )

    second = rainfall.derive(
        counter("2026-12-23T18:30:00Z", 13.20),
        now,
    )

    assert first.value == 0.19

    assert second.value == 0.39

    assert len(provider.queries) == 1


def test_latest_rainfall_midnight_key_transition():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
        counter("2026-12-24T04:59:57Z", 13.92),
    ])

    rainfall = LatestDailyRainfall(provider)

    first = rainfall.derive(
        counter("2026-12-23T19:00:00Z", 13.92),
        timestamp("2026-12-23T19:01:00Z"),
    )

    second = rainfall.derive(
        counter("2026-12-24T05:01:00Z", 13.94),
        timestamp("2026-12-24T05:02:00Z"),
    )

    assert first.value == 1.11

    assert second.value == 0.02

    assert len(provider.queries) == 2

    assert provider.queries[0].start == timestamp(
        "2026-12-22T05:00:00Z"
    )

    assert provider.queries[1].start == timestamp(
        "2026-12-23T05:00:00Z"
    )


def test_latest_rainfall_independent_sensor_keys():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:00Z", 12.81, "WS02"),
        counter("2026-12-23T04:59:00Z", 4.00, "WS03"),
    ])

    rainfall = LatestDailyRainfall(provider)

    now = timestamp("2026-12-23T19:00:00Z")

    first = rainfall.derive(
        counter("2026-12-23T18:00:00Z", 13.00, "WS02"),
        now,
    )

    second = rainfall.derive(
        counter("2026-12-23T18:00:00Z", 4.25, "WS03"),
        now,
    )

    assert first.value == 0.19

    assert second.value == 0.25

    assert len(provider.queries) == 2


def test_latest_rainfall_missing_baseline_not_cached():

    provider = RecordingProvider([])

    rainfall = LatestDailyRainfall(provider)

    latest = counter(
        "2026-12-23T18:00:00Z",
        13.00,
    )

    now = timestamp("2026-12-23T19:00:00Z")

    assert rainfall.derive(latest, now) is None

    provider.observations.append(
        counter("2026-12-23T04:59:57Z", 12.81)
    )

    recovered = rainfall.derive(latest, now)

    assert recovered.value == 0.19

    assert len(provider.queries) == 2


def test_latest_rainfall_explicit_cache_invalidation():

    provider = RecordingProvider([
        counter("2026-12-23T04:58:00Z", 12.80),
    ])

    rainfall = LatestDailyRainfall(provider)

    latest = counter(
        "2026-12-23T18:00:00Z",
        13.00,
    )

    now = timestamp("2026-12-23T19:00:00Z")

    assert rainfall.derive(latest, now).value == 0.20

    provider.observations.append(
        counter("2026-12-23T04:59:00Z", 12.81)
    )

    # The previously resolved baseline remains retained.

    assert rainfall.derive(latest, now).value == 0.20

    rainfall.clear_baselines()

    assert rainfall.derive(latest, now).value == 0.19

    assert len(provider.queries) == 2


def test_latest_rainfall_previous_day_counter_unavailable():

    provider = RecordingProvider([])

    rainfall = LatestDailyRainfall(provider)

    result = rainfall.derive(
        counter("2026-12-23T04:59:57Z", 12.81),
        timestamp("2026-12-23T05:01:00Z"),
    )

    assert result is None

    assert len(provider.queries) == 0


def test_latest_rainfall_future_counter_unavailable():

    provider = RecordingProvider([])

    rainfall = LatestDailyRainfall(provider)

    result = rainfall.derive(
        counter("2026-12-23T19:01:00Z", 13.00),
        timestamp("2026-12-23T19:00:00Z"),
    )

    assert result is None

    assert len(provider.queries) == 0


def test_latest_rainfall_negative_difference_unavailable():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
    ])

    rainfall = LatestDailyRainfall(provider)

    now = timestamp("2026-12-23T19:00:00Z")

    valid = rainfall.derive(
        counter("2026-12-23T18:00:00Z", 13.00),
        now,
    )

    invalid = rainfall.derive(
        counter("2026-12-23T18:30:00Z", 0.10),
        now,
    )

    assert valid.value == 0.19

    assert invalid is None

    assert len(provider.queries) == 1


def test_latest_rainfall_zero_is_available():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
    ])

    rainfall = LatestDailyRainfall(provider)

    result = rainfall.derive(
        counter("2026-12-23T18:00:00Z", 12.81),
        timestamp("2026-12-23T19:00:00Z"),
    )

    assert result is not None

    assert result.value == 0.0


def test_latest_rainfall_preserves_observation_timestamp():

    provider = RecordingProvider([
        counter("2026-12-23T04:59:57Z", 12.81),
    ])

    rainfall = LatestDailyRainfall(provider)

    latest = counter(
        "2026-12-23T18:00:00Z",
        13.00,
    )

    result = rainfall.derive(
        latest,
        timestamp("2026-12-23T19:00:00Z"),
    )

    assert result.observed_at == latest.observed_at

    assert result.sensor_id == latest.sensor_id

    assert result.measurement_id == "rainfall_today"

    assert result.unit == "in"