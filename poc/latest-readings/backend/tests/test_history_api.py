"""
Verify the historical API contract, request boundaries,
interval semantics and archive failure handling.

Tests use deterministic clocks and injected observation
providers without accessing the live acquisition archive.
"""

from datetime import datetime, timedelta, timezone

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from observations import Observation

from history_api import create_history_router

from history_api_models import (
    HistoricalInterval,
    HistoricalSeries,
    HistoricalReadings,
)


NOW = datetime(
    2026, 12, 20, 12, 3, 47,
    tzinfo=timezone.utc,
)

END = NOW.replace(second=0, microsecond=0)
START = END - timedelta(minutes=3)


class FakeProvider:

    def __init__(self, observations=(), error=None):
        self.observations = list(observations)
        self.error = error
        self.queries = []

    def retrieve(self, query):

        self.queries.append(query)

        if self.error is not None:
            raise self.error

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


def make_client(provider, now=NOW):

    app = FastAPI()

    app.include_router(
        create_history_router(
            provider,
            clock=lambda: now,
        )
    )

    return TestClient(app)


def observation(
    seconds,
    value,
    sensor="WS02",
    measurement="temperature",
    unit="F",
):
    return Observation(
        sensor_id=sensor,
        measurement_id=measurement,
        value=value,
        unit=unit,
        observed_at=START + timedelta(seconds=seconds),
    )


def find_series(data, sensor, measurement):

    return next(
        series
        for series in data["series"]
        if (
            series["sensor_id"] == sensor
            and series["measurement_id"] == measurement
        )
    )


def test_default_eight_hour_window():

    provider = FakeProvider()
    client = make_client(provider)

    response = client.get("/api/weather/history")

    assert response.status_code == 200

    data = response.json()

    assert data["schema_version"] == "1.0"
    assert data["interval_seconds"] == 60
    assert data["interval_count"] == 480
    assert len(data["series"]) == 5

    assert provider.queries[0].end == END

    assert provider.queries[0].start == (
        END - timedelta(hours=8)
    )


def test_completed_minute_boundaries():

    provider = FakeProvider()
    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    data = response.json()

    assert datetime.fromisoformat(
        data["window_start"]
    ) == START

    assert datetime.fromisoformat(
        data["window_end"]
    ) == END

    assert data["interval_count"] == 3


def test_observation_query_contract():

    provider = FakeProvider()
    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    query, rainfall_query = provider.queries

    assert query.start == START
    assert query.end == END

    assert query.sensor_ids == frozenset({
        "WS02", "WS04"
    })

    assert query.measurement_ids == frozenset({
        "temperature", "humidity"
    })

    assert query.include_baseline is False

    assert rainfall_query.start == datetime(
        2026, 12, 19, 5, 0,
        tzinfo=timezone.utc,
    )

    assert rainfall_query.end == END

    assert rainfall_query.sensor_ids == frozenset({
        "WS02"
    })

    assert rainfall_query.measurement_ids == frozenset({
        "rain_counter"
    })

    assert rainfall_query.include_baseline is False


def test_interval_serialization():

    provider = FakeProvider([
        observation(0, 60),
        observation(20, 62),
        observation(125, 70),
    ])

    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    series = find_series(
        response.json(),
        "WS02",
        "temperature",
    )

    assert series["unit"] == "F"

    assert series["intervals"] == [
        {"value": 61.0, "count": 2},
        {"value": None, "count": 0},
        {"value": 70.0, "count": 1},
    ]


def test_multiple_measurement_series():

    provider = FakeProvider([
        observation(0, 60),
        observation(
            0, 70,
            sensor="WS04",
        ),
        observation(
            0, 85,
            measurement="humidity",
            unit="%",
        ),
        observation(
            0, 75,
            sensor="WS04",
            measurement="humidity",
            unit="%",
        ),
    ])

    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    data = response.json()

    expected = {
        ("WS02", "temperature"): 60,
        ("WS02", "humidity"): 85,
        ("WS04", "temperature"): 70,
        ("WS04", "humidity"): 75,
        ("WS02", "rainfall_today"): None,
    }

    for series in data["series"]:

        identity = (
            series["sensor_id"],
            series["measurement_id"],
        )

        expected_value = expected[identity]

        assert series["intervals"][0] == {
            "value": expected_value,
            "count": 0 if expected_value is None else 1,
        }


def test_empty_archive_result():

    client = make_client(FakeProvider())

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    for series in response.json()["series"]:

        assert series["intervals"] == [
            {"value": None, "count": 0},
            {"value": None, "count": 0},
            {"value": None, "count": 0},
        ]


@pytest.mark.parametrize("lookback", [1, 480])
def test_valid_lookback_limits(lookback):

    client = make_client(FakeProvider())

    response = client.get(
        "/api/weather/history",
        params={"lookback_minutes": lookback},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["interval_count"] == lookback

    assert all(
        len(series["intervals"]) == lookback
        for series in data["series"]
    )


@pytest.mark.parametrize(
    "lookback",
    [0, -1, 481, 1.5, "invalid"],
)
def test_invalid_lookback(lookback):

    provider = FakeProvider()

    client = make_client(provider)

    response = client.get(
        "/api/weather/history",
        params={"lookback_minutes": lookback},
    )

    assert response.status_code == 422
    assert not provider.queries


def test_archive_failure():

    provider = FakeProvider(
        error=PermissionError("Internal archive details")
    )

    client = make_client(provider)

    response = client.get("/api/weather/history")

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Historical observations unavailable"
    }


def test_no_store_cache_policy():

    client = make_client(FakeProvider())

    response = client.get("/api/weather/history")

    assert response.headers["Cache-Control"] == "no-store"


def test_retrieval_is_on_demand():

    provider = FakeProvider()
    client = make_client(provider)

    assert not provider.queries

    client.get("/api/weather/history")
    client.get("/api/weather/history")

    assert len(provider.queries) == 4

    assert [
        query.measurement_ids
        for query in provider.queries
    ] == [
        frozenset({"temperature", "humidity"}),
        frozenset({"rain_counter"}),
        frozenset({"temperature", "humidity"}),
        frozenset({"rain_counter"}),
    ]


def test_openapi_registration():

    client = make_client(FakeProvider())

    document = client.get("/openapi.json").json()

    assert "/api/weather/history" in document["paths"]

    assert "HistoricalInterval" in (
        document["components"]["schemas"]
    )


@pytest.mark.parametrize(
    ("value", "count"),
    [
        (None, 0),
        (0.0, 1),
        (62.5, 3),
    ],
)
def test_valid_interval_model(value, count):

    interval = HistoricalInterval(
        value=value,
        count=count,
    )

    assert interval.value == value
    assert interval.count == count


@pytest.mark.parametrize(
    ("value", "count"),
    [
        (None, 1),
        (60.0, 0),
        (60.0, -1),
        (60.0, 1.5),
        (60.0, True),
        (float("nan"), 1),
        (float("inf"), 1),
        (float("-inf"), 1),
    ],
)
def test_invalid_interval_model(value, count):

    with pytest.raises(ValidationError):

        HistoricalInterval(
            value=value,
            count=count,
        )


def empty_series(interval_count):

    return HistoricalSeries(
        sensor_id="WS02",
        sensor_name="Outdoor Weather Station",
        measurement_id="temperature",
        unit="F",
        intervals=[
            HistoricalInterval(value=None, count=0)
            for _ in range(interval_count)
        ],
    )


def response_model(series, interval_count=3):

    return HistoricalReadings(
        window_start=START,
        window_end=END,
        interval_seconds=60,
        interval_count=interval_count,
        series=series,
    )


def test_valid_response_model():

    result = response_model([empty_series(3)])

    assert result.interval_count == 3


def test_incorrect_series_cardinality():

    with pytest.raises(ValidationError):
        response_model([empty_series(2)])


def test_inconsistent_window_duration():

    with pytest.raises(ValidationError):
        response_model(
            [empty_series(2)],
            interval_count=2,
        )


def test_duplicate_series_rejected():

    with pytest.raises(ValidationError):
        response_model([
            empty_series(3),
            empty_series(3),
        ])

def rain_observation(
    observed_at,
    value,
    sensor="WS02",
):

    return Observation(
        sensor_id=sensor,
        measurement_id="rain_counter",
        value=value,
        unit="in",
        observed_at=datetime.fromisoformat(
            observed_at
        ),
    )


def test_rainfall_series_serialization():

    provider = FakeProvider([
        rain_observation(
            "2026-12-20T04:59:57Z",
            12.54,
        ),
        rain_observation(
            "2026-12-20T12:00:03Z",
            12.60,
        ),
        rain_observation(
            "2026-12-20T12:00:22Z",
            12.61,
        ),
        rain_observation(
            "2026-12-20T12:00:41Z",
            12.63,
        ),
        rain_observation(
            "2026-12-20T12:02:10Z",
            12.65,
        ),
    ])

    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    series = find_series(
        response.json(),
        "WS02",
        "rainfall_today",
    )

    assert series["unit"] == "in"

    intervals = series["intervals"]

    assert intervals[0]["value"] == pytest.approx(
        (0.06 + 0.07 + 0.09) / 3
    )

    assert intervals[0]["count"] == 3

    assert intervals[1] == {
        "value": None,
        "count": 0,
    }

    assert intervals[2]["value"] == pytest.approx(0.11)

    assert intervals[2]["count"] == 1


def test_historical_rainfall_missing_baseline():

    provider = FakeProvider([
        rain_observation(
            "2026-12-20T12:00:03Z",
            12.60,
        ),
    ])

    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    series = find_series(
        response.json(),
        "WS02",
        "rainfall_today",
    )

    assert series["intervals"] == [
        {"value": None, "count": 0},
        {"value": None, "count": 0},
        {"value": None, "count": 0},
    ]


def test_historical_rainfall_midnight_reset():

    provider = FakeProvider([
        rain_observation(
            "2026-12-19T04:59:00Z",
            12.00,
        ),
        rain_observation(
            "2026-12-20T04:59:10Z",
            12.80,
        ),
        rain_observation(
            "2026-12-20T04:59:40Z",
            12.81,
        ),
        rain_observation(
            "2026-12-20T05:00:10Z",
            12.81,
        ),
        rain_observation(
            "2026-12-20T05:00:40Z",
            12.83,
        ),
    ])

    client = make_client(
        provider,
        now=datetime.fromisoformat(
            "2026-12-20T05:02:47Z"
        ),
    )

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 200

    series = find_series(
        response.json(),
        "WS02",
        "rainfall_today",
    )

    intervals = series["intervals"]

    assert intervals[0]["value"] == pytest.approx(
        0.805
    )

    assert intervals[0]["count"] == 2

    assert intervals[1]["value"] == pytest.approx(
        0.01
    )

    assert intervals[1]["count"] == 2

    assert intervals[2] == {
        "value": None,
        "count": 0,
    }

    assert provider.queries[1].start == datetime(
        2026, 12, 18, 5, 0,
        tzinfo=timezone.utc,
    )


def test_historical_rainfall_archive_failure():

    class RainfallFailureProvider(FakeProvider):

        def retrieve(self, query):

            observations = super().retrieve(query)

            if query.measurement_ids == frozenset({
                "rain_counter"
            }):

                raise PermissionError(
                    "Internal rainfall archive details"
                )

            return observations

    provider = RainfallFailureProvider()

    client = make_client(provider)

    response = client.get(
        "/api/weather/history?lookback_minutes=3"
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Historical observations unavailable"
    }

    assert len(provider.queries) == 2