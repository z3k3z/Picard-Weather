"""
Verify daily rainfall integration at the public
latest-readings provider boundary.
"""

import json

from datetime import datetime

from readings import LatestReadingsProvider


NOW = datetime.fromisoformat(
    "2026-12-23T19:00:00Z"
)


def rain_record(timestamp, value):

    return {
        "time": timestamp,
        "model": "Acurite-5n1",
        "id": 1534,
        "channel": "B",
        "message_type": 49,
        "sequence_num": 0,
        "battery_ok": 1,
        "rain_in": value,
        "mic": "CHECKSUM",
    }


def write_archive(directory, records):

    archive = directory / "2026-12-23.jsonl"

    archive.write_text(
        "".join(
            json.dumps(record) + "\n"
            for record in records
        ),
        encoding="utf-8",
    )


def get_measurements(directory):

    provider = LatestReadingsProvider(
        directory,
        clock=lambda: NOW,
    )

    response = provider.get_latest()

    sensor = next(
        sensor
        for sensor in response.sensors
        if sensor.sensor_id == "WS02"
    )

    return {
        item.measurement_id: item
        for item in sensor.measurements
    }


def test_public_daily_rainfall(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T04:59:57Z", 12.81),
        rain_record("2026-12-23T18:30:00Z", 13.92),
    ])

    measurements = get_measurements(tmp_path)

    rainfall = measurements["rainfall_today"]

    assert rainfall.value == 1.11

    assert rainfall.unit == "in"

    assert rainfall.observed_at == datetime.fromisoformat(
        "2026-12-23T18:30:00Z"
    )

    assert "rain_counter" not in measurements


def test_public_zero_rainfall(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T04:59:57Z", 12.81),
        rain_record("2026-12-23T18:30:00Z", 12.81),
    ])

    rainfall = get_measurements(
        tmp_path
    )["rainfall_today"]

    assert rainfall.value == 0.0

    assert rainfall.observed_at is not None


def test_public_missing_baseline(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T18:30:00Z", 13.92),
    ])

    rainfall = get_measurements(
        tmp_path
    )["rainfall_today"]

    assert rainfall.value is None

    assert rainfall.observed_at is None


def test_public_previous_day_reading_only(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T04:59:57Z", 12.81),
    ])

    rainfall = get_measurements(
        tmp_path
    )["rainfall_today"]

    assert rainfall.value is None

    assert rainfall.observed_at is None


def test_public_negative_latest_difference(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T04:59:57Z", 12.81),
        rain_record("2026-12-23T18:00:00Z", 13.00),
        rain_record("2026-12-23T18:30:00Z", 0.10),
    ])

    rainfall = get_measurements(
        tmp_path
    )["rainfall_today"]

    assert rainfall.value is None

    assert rainfall.observed_at is None


def test_public_empty_archive(tmp_path):

    measurements = get_measurements(tmp_path)

    rainfall = measurements["rainfall_today"]

    assert rainfall.value is None

    assert rainfall.observed_at is None

    assert rainfall.unit == "in"


def test_other_measurements_preserved(tmp_path):

    write_archive(tmp_path, [
        rain_record("2026-12-23T04:59:57Z", 12.81),
        rain_record("2026-12-23T18:30:00Z", 13.92),
        {
            "time": "2026-12-23T18:30:19Z",
            "model": "Acurite-5n1",
            "id": 1534,
            "channel": "B",
            "message_type": 56,
            "temperature_F": 62.5,
            "humidity": 92,
            "battery_ok": 1,
            "mic": "CHECKSUM",
        },
    ])

    measurements = get_measurements(tmp_path)

    assert measurements["temperature"].value == 62.5

    assert measurements["humidity"].value == 92

    assert measurements["battery_ok"].value is True

    assert measurements["rainfall_today"].value == 1.11

    assert len(measurements) == 6