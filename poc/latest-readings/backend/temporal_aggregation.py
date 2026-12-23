"""
Picard Weather - Temporal Measurement Aggregation

Role
----
Reduce normalized numeric observations into fixed-duration
temporal intervals for historical retrieval and presentation.

Responsibilities
----------------
- Establish common temporal aggregation boundaries.
- Assign observations to non-overlapping intervals.
- Calculate arithmetic means.
- Preserve the contributing sample count.
- Represent missing observations explicitly.
- Produce chronologically ordered measurement series.

Scope Boundaries
----------------
This module does not perform acquisition, persistence,
observation retrieval, normalization, deduplication,
API serialization or presentation.

Requirements
------------
- Support configurable aggregation durations.
- Support multiple sensors and measurement types.
- Remain independent of storage technology.
- Produce identical temporal boundaries across series.
- Preserve missing-data intervals.
- Support deterministic execution.

Semantics
---------
Aggregation windows are start-inclusive and end-exclusive.

Intervals are anchored to the supplied window start.
The window duration must be an exact multiple of the
interval duration.

Each observation contributes to exactly one interval.

Arithmetic means are calculated from received numeric
samples, not from elapsed-time-weighted measurements.

An interval containing no valid samples has a mean of
None and a sample count of zero.

A single valid sample is sufficient to populate an interval.

Input observations are expected to be normalized and
deduplicated by the observation provider.

Boolean, nonnumeric and nonfinite measurement values
are excluded.

Incompatible measurement units are rejected.

No interpolation, extrapolation or carry-forward is performed.

Constraints
-----------
Timestamps must be timezone-aware.

Window boundaries are normalized to UTC.

Interval duration must be a positive integer number
of seconds.

Series identities must be unique within an aggregation request.

Arithmetic averaging is suitable only for measurements
whose semantics permit this operation.

POC Limitations
---------------
No minimum sample count beyond one is required.

Sample counts indicate received observations, not
measurement coverage throughout an interval.

No physical plausibility filtering is performed.

Results and contributing samples are materialized in memory.

Counter, circular and state-based measurement aggregation
are outside the scope of this module.

Migration Considerations
------------------------
Future archive resolution reduction may require additional
statistics, coverage information and measurement-specific
aggregation strategies.

Aggregated means must not subsequently be averaged without
consideration of their contributing sample counts.

Storage and API contracts should remain independent of
this internal implementation.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite
from statistics import fmean

from observations import Observation


@dataclass(frozen=True, slots=True)
class AggregationWindow:
    """Define a contiguous sequence of complete intervals."""

    start: datetime
    end: datetime
    interval_seconds: int

    def __post_init__(self) -> None:

        if (
            self.start.utcoffset() is None
            or self.end.utcoffset() is None
        ):
            raise ValueError(
                "Window timestamps must be timezone-aware"
            )

        if (
            type(self.interval_seconds) is not int
            or self.interval_seconds <= 0
        ):
            raise ValueError(
                "Interval duration must be a positive integer"
            )

        object.__setattr__(
            self,
            "start",
            self.start.astimezone(timezone.utc),
        )

        object.__setattr__(
            self,
            "end",
            self.end.astimezone(timezone.utc),
        )

        if self.start >= self.end:
            raise ValueError(
                "Window start must precede window end"
            )

        if (self.end - self.start) % self.interval:
            raise ValueError(
                "Window must contain complete intervals"
            )

    @property
    def interval(self) -> timedelta:
        return timedelta(seconds=self.interval_seconds)

    @property
    def bucket_count(self) -> int:
        return (self.end - self.start) // self.interval


@dataclass(frozen=True, slots=True)
class SeriesDefinition:
    """Identify a numeric measurement series."""

    sensor_id: str
    measurement_id: str
    unit: str

    @property
    def identity(self) -> tuple[str, str]:
        return self.sensor_id, self.measurement_id


@dataclass(frozen=True, slots=True)
class AggregateBucket:
    """Represent the received samples within one interval."""

    start: datetime
    mean: float | None
    sample_count: int


@dataclass(frozen=True, slots=True)
class AggregatedSeries:
    """Represent a complete, chronologically ordered series."""

    definition: SeriesDefinition
    buckets: tuple[AggregateBucket, ...]


def aggregate_observations(
    observations: Iterable[Observation],
    definitions: Iterable[SeriesDefinition],
    window: AggregationWindow,
) -> tuple[AggregatedSeries, ...]:
    """
    Aggregate selected numeric observations into fixed intervals.

    Output series preserve the order of their definitions.
    Observations outside the window or outside the requested
    series are ignored.

    Empty intervals are retained.

    The input provider is responsible for observation
    normalization and duplicate elimination.
    """

    definitions = tuple(definitions)

    selected = {
        definition.identity: definition
        for definition in definitions
    }

    if len(selected) != len(definitions):
        raise ValueError(
            "Duplicate series definitions"
        )

    samples: dict[
        tuple[str, str],
        list[list[float]],
    ] = {
        definition.identity: [
            [] for _ in range(window.bucket_count)
        ]
        for definition in definitions
    }

    interval = window.interval

    for observation in observations:

        identity = (
            observation.sensor_id,
            observation.measurement_id,
        )

        definition = selected.get(identity)

        if definition is None:
            continue

        if observation.observed_at.utcoffset() is None:
            raise ValueError(
                "Observation timestamp must be timezone-aware"
            )

        observed_at = observation.observed_at.astimezone(
            timezone.utc
        )

        if not window.start <= observed_at < window.end:
            continue

        if observation.unit != definition.unit:
            raise ValueError(
                f"Incompatible observation unit for {identity}"
            )

        value = observation.value

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
        ):
            continue

        try:
            numeric_value = float(value)
        except OverflowError:
            continue

        if not isfinite(numeric_value):
            continue

        bucket_index = (
            observed_at - window.start
        ) // interval

        samples[identity][bucket_index].append(
            numeric_value
        )

    result = []

    for definition in definitions:

        buckets = tuple(
            AggregateBucket(
                start=window.start + index * interval,
                mean=fmean(values) if values else None,
                sample_count=len(values),
            )
            for index, values in enumerate(
                samples[definition.identity]
            )
        )

        result.append(
            AggregatedSeries(
                definition=definition,
                buckets=buckets,
            )
        )

    return tuple(result)
