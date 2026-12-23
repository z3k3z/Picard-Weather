"""
Picard Weather - Historical API Contracts

Role
----
Define versioned public contracts for temporally
aggregated observation series.

Responsibilities
----------------
- Represent common temporal boundaries.
- Represent measurement series and their intervals.
- Enforce interval-level value and count consistency.

Semantics
---------
Window boundaries are start-inclusive and end-exclusive.

An interval's temporal position is derived from its
array index, window_start and interval_seconds.

Each interval contains a value and contributing
observation count.

The value represents the arithmetic mean of received
numeric observations.

A zero count requires a null value.
A positive count requires a finite numeric value.

Sample counts do not establish continuous temporal
coverage within an interval.

All series contain exactly interval_count intervals.

Presentation precision is the responsibility of the client.
"""

from datetime import timedelta
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    FiniteFloat,
    model_validator,
)


class HistoricalInterval(BaseModel):
    """Represent the aggregate result of one interval."""

    value: FiniteFloat | None

    count: int = Field(
        ge=0,
        strict=True,
    )

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:

        if (self.value is None) != (self.count == 0):
            raise ValueError(
                "Interval value and count are inconsistent"
            )

        return self


class HistoricalSeries(BaseModel):
    """Represent a sensor measurement over a common window."""

    sensor_id: str
    sensor_name: str
    measurement_id: str
    unit: str

    intervals: list[HistoricalInterval]


class HistoricalReadings(BaseModel):
    """Represent a versioned historical retrieval result."""

    schema_version: Literal["1.0"] = "1.0"

    window_start: AwareDatetime
    window_end: AwareDatetime

    interval_seconds: int = Field(gt=0)
    interval_count: int = Field(gt=0)

    series: list[HistoricalSeries]

    @model_validator(mode="after")
    def validate_window(self) -> Self:

        expected_duration = timedelta(
            seconds=(
                self.interval_seconds
                * self.interval_count
            )
        )

        if (
            self.window_end - self.window_start
            != expected_duration
        ):
            raise ValueError(
                "Historical window duration is inconsistent"
            )

        identities = set()

        for series in self.series:

            if len(series.intervals) != self.interval_count:
                raise ValueError(
                    "Series interval count is inconsistent"
                )

            identity = (
                series.sensor_id,
                series.measurement_id,
            )

            if identity in identities:
                raise ValueError(
                    "Duplicate historical series"
                )

            identities.add(identity)

        return self
