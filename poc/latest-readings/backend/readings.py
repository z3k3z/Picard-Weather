import json
from datetime import datetime, timezone
from pathlib import Path

from models import LatestReadings, Measurement

"""
- reserve the original measurement units.
- Interpret the acquisition timestamps explicitly as UTC.
- Identify our existing AcuRite Iris by model, identifier and channel.
- Retrieve the latest value of each measurement independently.
- Search previous daily files if necessary.
- Ignore incomplete JSON records that might be encountered during concurrent acquisition.
- Perform no historical analysis or aggregation.
"""

class LatestReadingsProvider:

    def __init__(self, archive_dir: Path):
        self.archive_dir = archive_dir

    def get_latest(self) -> LatestReadings:
        readings = LatestReadings(
            sensor_id="WS02",
            sensor_name="AcuRite Iris",
        )

        fields = {
            "temperature_F": ("temperature", "F"),
            "humidity": ("humidity", "%"),
            "wind_avg_km_h": ("wind_speed", "km/h"),
            "wind_dir_deg": ("wind_direction", "deg"),
            "rain_in": ("rain_counter", "in"),
            "battery_ok": ("battery_ok", ""),
        }

        remaining = set(fields)

        files = sorted(
            self.archive_dir.glob("*.jsonl"),
            reverse=True,
        )

        for path in files:
            with path.open(encoding="utf-8") as source:
                lines = source.readlines()

            for line in reversed(lines):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if (
                    record.get("model") != "Acurite-5n1"
                    or record.get("id") != 1534
                    or record.get("channel") != "B"
                ):
                    continue

                observed_at = datetime.fromisoformat(
                    record["time"]
                )

                if observed_at.tzinfo is None:
                    observed_at = observed_at.replace(
                        tzinfo=timezone.utc
                    )

                for key in list(remaining):
                    if key not in record:
                        continue

                    attribute, unit = fields[key]

                    value = record[key]

                    if key == "battery_ok":
                        value = bool(value)

                    setattr(
                        readings,
                        attribute,
                        Measurement(
                            value=value,
                            unit=unit,
                            observed_at=observed_at,
                        ),
                    )

                    remaining.remove(key)

                if not remaining:
                    return readings

        return readings
