import json
from datetime import datetime, timezone
from pathlib import Path

from models import LatestReadings, Measurement, SensorReadings
from sensors import SENSOR_REGISTRY


class LatestReadingsProvider:

    def __init__(self, archive_dir: Path):
        self.archive_dir = archive_dir

    def get_latest(self) -> LatestReadings:

        sensor_lookup = {
            (
                sensor.rf_model,
                sensor.rf_id,
                sensor.rf_channel,
            ): sensor
            for sensor in SENSOR_REGISTRY
        }

        collected = {
            sensor.sensor_id: {}
            for sensor in SENSOR_REGISTRY
        }

        remaining = sum(
            len(sensor.measurements)
            for sensor in SENSOR_REGISTRY
        )

        archive_files = sorted(
            self.archive_dir.glob("*.jsonl"),
            reverse=True,
        )

        for archive_file in archive_files:

            if remaining == 0:
                break

            with archive_file.open(
                "r", encoding="utf-8"
            ) as handle:
                lines = handle.readlines()

            for line in reversed(lines):

                if remaining == 0:
                    break

                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if not isinstance(record, dict):
                    continue

                rf_identity = (
                    record.get("model"),
                    record.get("id"),
                    record.get("channel"),
                )

                sensor = sensor_lookup.get(rf_identity)

                if sensor is None:
                    continue

                try:
                    observed_at = datetime.fromisoformat(
                        record["time"]
                    )
                except (KeyError, ValueError, TypeError):
                    continue

                if observed_at.tzinfo is None:
                    observed_at = observed_at.replace(
                        tzinfo=timezone.utc
                    )

                measurements = collected[sensor.sensor_id]

                for definition in sensor.measurements:

                    measurement_id = definition.measurement_id

                    if measurement_id in measurements:
                        continue

                    value = record.get(definition.source_field)

                    if value is None:
                        continue

                    if definition.converter is not None:
                        value = definition.converter(value)

                    measurements[measurement_id] = Measurement(
                        measurement_id=measurement_id,
                        value=value,
                        unit=definition.unit,
                        observed_at=observed_at,
                    )

                    remaining -= 1

        result = LatestReadings()

        for sensor in SENSOR_REGISTRY:

            sensor_readings = SensorReadings(
                sensor_id=sensor.sensor_id,
                sensor_name=sensor.sensor_name,
            )

            for definition in sensor.measurements:

                measurement = collected[sensor.sensor_id].get(
                    definition.measurement_id
                )

                if measurement is None:
                    measurement = Measurement(
                        measurement_id=definition.measurement_id,
                        value=None,
                        unit=definition.unit,
                        observed_at=None,
                    )

                sensor_readings.measurements.append(measurement)

            result.sensors.append(sensor_readings)

        return result
