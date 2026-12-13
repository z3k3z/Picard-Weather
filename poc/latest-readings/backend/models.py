from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Measurement(BaseModel, Generic[T]):
    value: T
    unit: str
    observed_at: datetime


class LatestReadings(BaseModel):
    sensor_id: str
    sensor_name: str
    temperature: Measurement[float] | None = None
    humidity: Measurement[float] | None = None
    wind_speed: Measurement[float] | None = None
    wind_direction: Measurement[float] | None = None
    rain_counter: Measurement[float] | None = None
    battery_ok: Measurement[bool] | None = None
