"""
Picard Weather - Daily Rainfall Accumulation

Role
----
Derive calendar-day rainfall accumulation from normalized
cumulative rainfall counter observations.

Responsibilities
----------------
- Establish local calendar-day temporal boundaries.
- Resolve the preceding calendar day's baseline.
- Derive rainfall accumulation observations.
- Retrieve the source observations required for derivation.

Requirements
------------
- Use the latest valid rain counter observation from the
  preceding local calendar day as the baseline.
- Support historical windows spanning multiple days.
- Reset accumulation using each day's applicable baseline.
- Preserve source observation timestamps.
- Support independent sensor identities.
- Exclude observations for which accumulation is unavailable.

Semantics
---------
Daily rainfall is the observed cumulative counter value
minus the preceding calendar day's baseline.

Derived observations represent calculated environmental
measurements associated with actual received observations.

No observations are synthesized.

A missing baseline does not imply zero rainfall.

Reception gaps do not invalidate otherwise recoverable
accumulation.

Temporal attribution across midnight is approximate and
depends upon available observations.

Negative differences from the baseline are excluded.

Constraints
-----------
Counter observations must be finite, nonnegative,
numeric values expressed in inches.

Query boundaries and returned timestamps are UTC.

Local calendar boundaries are established using the
configured time zone, including daylight saving changes.

Scope Boundaries
----------------
This module does not calculate rainfall rates, perform
temporal aggregation or render information.

POC Limitations
---------------
Counter rollover and battery replacement behavior remain
unresolved.

Counter continuity is assumed for nonnegative differences
from the applicable baseline.

No correction for counter discontinuities is attempted.

Migration Considerations
------------------------
Baseline retrieval may eventually be performed against
indexed or persisted daily counter reference information.

Derived measurement provenance and explicit data quality
metadata should be formalized during archive engineering.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Iterable
from zoneinfo import ZoneInfo

from observations import (
    Observation,
    ObservationProvider,
    ObservationQuery,
)


DEFAULT_TIME_ZONE = ZoneInfo("America/New_York")

SOURCE_MEASUREMENT_ID = "rain_counter"

DERIVED_MEASUREMENT_ID = "rainfall_today"

RAINFALL_UNIT = "in"


def local_midnight(
    day: date,
    zone: ZoneInfo,
) -> datetime:
    """
    Return the UTC timestamp associated with a local
    calendar day's midnight.
    """

    return datetime.combine(
        day,
        time.min,
        tzinfo=zone,
    ).astimezone(timezone.utc)


def _validate_window(
    start: datetime,
    end: datetime,
) -> tuple[datetime, datetime]:

    if (
        start.utcoffset() is None
        or end.utcoffset() is None
    ):
        raise ValueError(
            "Rainfall window must be timezone-aware"
        )

    start = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    if start >= end:
        raise ValueError(
            "Rainfall window start must precede end"
        )

    return start, end


def _counter_value(
    observation: Observation,
) -> Decimal | None:
    """
    Return a valid normalized counter value.

    Reject incompatible measurements, units and
    nonnumeric or nonfinite values.
    """

    if observation.measurement_id != SOURCE_MEASUREMENT_ID:
        return None

    if observation.unit != RAINFALL_UNIT:
        return None

    value = observation.value

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
    ):
        return None

    result = Decimal(str(value))

    if not result.is_finite() or result < 0:
        return None

    return result


def derive_daily_rainfall(
    observations: Iterable[Observation],
    start: datetime,
    end: datetime,
    *,
    zone: ZoneInfo = DEFAULT_TIME_ZONE,
) -> list[Observation]:
    """
    Derive daily rainfall observations within the requested
    half-open temporal window.

    The supplied observations must include the preceding
    calendar days required for baseline resolution.
    """

    start, end = _validate_window(start, end)

    # Latest valid counter observation for each
    # sensor and local calendar day.

    daily_counters: dict[
        tuple[str, date],
        tuple[datetime, Decimal],
    ] = {}

    valid_observations: list[
        tuple[Observation, datetime, Decimal]
    ] = []


    for observation in observations:

        if observation.observed_at.utcoffset() is None:
            raise ValueError(
                "Counter observation must be timezone-aware"
            )

        observed_at = observation.observed_at.astimezone(
            timezone.utc
        )

        if observed_at >= end:
            continue

        value = _counter_value(observation)

        if value is None:
            continue

        day = observed_at.astimezone(zone).date()

        identity = (
            observation.sensor_id,
            day,
        )

        previous = daily_counters.get(identity)

        if previous is None or observed_at > previous[0]:

            daily_counters[identity] = (
                observed_at,
                value,
            )

        valid_observations.append(
            (observation, observed_at, value)
        )


    derived: list[Observation] = []

    for observation, observed_at, value in valid_observations:

        if observed_at < start:
            continue

        day = observed_at.astimezone(zone).date()

        previous_day = day - timedelta(days=1)

        baseline = daily_counters.get(
            (
                observation.sensor_id,
                previous_day,
            )
        )

        if baseline is None:
            continue

        baseline_value = baseline[1]

        accumulation = value - baseline_value

        if accumulation < 0:
            continue

        derived.append(
            Observation(
                sensor_id=observation.sensor_id,
                measurement_id=DERIVED_MEASUREMENT_ID,
                value=float(accumulation),
                unit=RAINFALL_UNIT,
                observed_at=observed_at,
            )
        )


    derived.sort(
        key=lambda item: (
            item.observed_at,
            item.sensor_id,
        )
    )

    return derived


def retrieve_daily_rainfall(
    provider: ObservationProvider,
    start: datetime,
    end: datetime,
    *,
    sensor_ids: frozenset[str] | None = None,
    zone: ZoneInfo = DEFAULT_TIME_ZONE,
) -> list[Observation]:
    """
    Retrieve the source observations needed for daily
    rainfall derivation.

    Extend retrieval to the beginning of the calendar day
    preceding the first day of the requested window.

    Return derived observations only within the original
    requested temporal window.
    """

    start, end = _validate_window(start, end)

    first_day = start.astimezone(zone).date()

    baseline_day = first_day - timedelta(days=1)

    retrieval_start = local_midnight(
        baseline_day,
        zone,
    )

    observations = provider.retrieve(
        ObservationQuery(
            start=retrieval_start,
            end=end,
            sensor_ids=sensor_ids,
            measurement_ids=frozenset({
                SOURCE_MEASUREMENT_ID,
            }),
        )
    )

    return derive_daily_rainfall(
        observations,
        start,
        end,
        zone=zone,
    )