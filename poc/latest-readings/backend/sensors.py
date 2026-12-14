from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class MeasurementDefinition:
    measurement_id: str
    source_field: str
    unit: str
    converter: Callable | None = None


@dataclass(frozen=True)
class SensorDefinition:
    sensor_id: str
    sensor_name: str
    rf_model: str
    rf_id: int
    rf_channel: str
    measurements: tuple[MeasurementDefinition, ...]


def celsius_to_fahrenheit(value: float) -> float:
    return round(value * 9 / 5 + 32, 2)


SENSOR_REGISTRY = (
    SensorDefinition(
        sensor_id="WS02",
        sensor_name="Outdoor Weather Station",
        rf_model="Acurite-5n1",
        rf_id=1534,
        rf_channel="B",
        measurements=(
            MeasurementDefinition(
                "temperature", "temperature_F", "F"
            ),
            MeasurementDefinition(
                "humidity", "humidity", "%"
            ),
            MeasurementDefinition(
                "wind_speed", "wind_avg_km_h", "km/h"
            ),
            MeasurementDefinition(
                "wind_direction", "wind_dir_deg", "deg"
            ),
            MeasurementDefinition(
                "rain_counter", "rain_in", "in"
            ),
            MeasurementDefinition(
                "battery_ok", "battery_ok", "", bool
            ),
        ),
    ),
    SensorDefinition(
        sensor_id="WS04",
        sensor_name="Greenhouse",
        rf_model="Acurite-Tower",
        rf_id=10392,
        rf_channel="C",
        measurements=(
            MeasurementDefinition(
                "temperature",
                "temperature_C",
                "F",
                celsius_to_fahrenheit,
            ),
            MeasurementDefinition(
                "humidity", "humidity", "%"
            ),
            MeasurementDefinition(
                "battery_ok", "battery_ok", "", bool
            ),
        ),
    ),
)
