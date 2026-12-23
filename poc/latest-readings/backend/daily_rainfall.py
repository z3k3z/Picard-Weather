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

from dataclasses import dataclass
from value_cache import ValueCache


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

@dataclass(frozen=True, slots=True)
class RainfallBaselineKey:
    """
    Identify a sensor-specific baseline associated
    with a local calendar day.
    """

    sensor_id: str

    baseline_date: date


class LatestDailyRainfall:
    """
    Role
    ----
    Derive the latest daily rainfall observation using
    cached previous-calendar-day counter baselines.

    Responsibilities
    ----------------
    - Resolve the applicable baseline identity.
    - Retrieve unavailable baseline values.
    - Delegate baseline retention to a generic cache.
    - Delegate rainfall calculation to the existing
      daily accumulation algorithm.

    Requirements
    ------------
    - Maintain independent sensor baselines.
    - Select the correct baseline across midnight.
    - Exclude observations from earlier calendar days.
    - Avoid caching unavailable baselines.
    - Preserve source observation timestamps.

    Scope Boundaries
    ----------------
    Cache synchronization and value retention belong
    to the generic ValueCache implementation.

    POC Limitations
    ---------------
    Resolved baselines are assumed immutable until
    explicitly invalidated.

    Retained baselines are not automatically evicted.

    Migration Considerations
    ------------------------
    Late-arriving historical observations may require
    selective invalidation or source revision identity.
    """

    def __init__(
        self,
        provider: ObservationProvider,
        *,
        zone: ZoneInfo = DEFAULT_TIME_ZONE,
    ):

        self._provider = provider

        self._zone = zone

        self._cache = ValueCache[
            RainfallBaselineKey,
            Observation | None,
        ]()


    def _retrieve_baseline(
        self,
        key: RainfallBaselineKey,
    ) -> Observation | None:
        """
        Execute the underlying baseline retrieval.

        This method is independent of cache policy.
        """

        start = local_midnight(
            key.baseline_date,
            self._zone,
        )

        end = local_midnight(
            key.baseline_date + timedelta(days=1),
            self._zone,
        )

        observations = self._provider.retrieve(
            ObservationQuery(
                start=start,
                end=end,
                sensor_ids=frozenset({
                    key.sensor_id,
                }),
                measurement_ids=frozenset({
                    SOURCE_MEASUREMENT_ID,
                }),
            )
        )

        return max(
            (
                item
                for item in observations
                if _counter_value(item) is not None
            ),
            key=lambda item: item.observed_at,
            default=None,
        )


    def _get_baseline(
        self,
        sensor_id: str,
        day: date,
    ) -> Observation | None:
        """
        Resolve the previous calendar day's baseline
        through the generic read-through cache.
        """

        key = RainfallBaselineKey(
            sensor_id=sensor_id,
            baseline_date=day - timedelta(days=1),
        )

        return self._cache.get_or_load(
            key,
            lambda: self._retrieve_baseline(key),
            cache_if=lambda value: value is not None,
        )


    def clear_baselines(self) -> None:
        """
        Explicitly invalidate all retained baselines.
        """

        self._cache.clear()


    def derive(
        self,
        counter: Observation,
        now: datetime,
    ) -> Observation | None:
        """
        Derive accumulation from the latest raw
        counter observation.

        Return None when the latest observation cannot
        establish the current day's accumulation.
        """

        if now.utcoffset() is None:

            raise ValueError(
                "Evaluation time must be timezone-aware"
            )

        if counter.observed_at.utcoffset() is None:

            raise ValueError(
                "Counter timestamp must be timezone-aware"
            )

        now = now.astimezone(timezone.utc)

        day = now.astimezone(self._zone).date()

        observed_at = counter.observed_at.astimezone(
            timezone.utc
        )

        if observed_at.astimezone(self._zone).date() != day:

            return None

        if observed_at >= now:

            return None

        if _counter_value(counter) is None:

            return None

        baseline = self._get_baseline(
            counter.sensor_id,
            day,
        )

        if baseline is None:

            return None

        derived = derive_daily_rainfall(
            [baseline, counter],
            local_midnight(day, self._zone),
            now,
            zone=self._zone,
        )

        return derived[-1] if derived else None