from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Measurement(BaseModel):
    measurement_id: str
    value: bool | int | float | str | None
    unit: str
    observed_at: datetime | None


class SensorReadings(BaseModel):
    sensor_id: str
    sensor_name: str
    measurements: list[Measurement] = Field(default_factory=list)


class LatestReadings(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    sensors: list[SensorReadings] = Field(default_factory=list)
