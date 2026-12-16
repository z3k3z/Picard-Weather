"""
Picard Weather - Cumulative Counter Analysis

Role
----
Derive accumulated quantities and average accumulation
rates from normalized cumulative counter observations.

Responsibilities
----------------
- Calculate counter accumulation within a time window.
- Calculate average accumulation rates.
- Evaluate counter continuity.
- Evaluate temporal attribution and reception gaps.
- Communicate analytical validity and availability.

Scope Boundaries
----------------
This module does not retrieve observations, manage
persistence, identify physical sensors, resolve counter
resets or schedule analytical processing.

Requirements
------------
- Support arbitrary cumulative counter measurements.
- Require a preceding baseline observation.
- Account for expected measurement reception cadence.
- Preserve accumulation across recoverable reception gaps.
- Reject temporally ambiguous accumulation.
- Detect negative counter transitions.
- Avoid numerical accumulation artifacts.
- Remain independent of storage implementation.

Semantics
---------
Analysis windows are start-inclusive and end-exclusive.

Under nominal reception conditions, counter increments
are attributed to their observation arrival timestamps.

When the interval between observations exceeds the
expected cadence plus tolerance, temporal resolution
is considered degraded.

Positive increments spanning the start boundary during
degraded reception cannot be reliably attributed to
the requested analysis window.

Positive increments occurring across reception gaps
entirely within the analysis window remain recoverable.

An unchanged counter across a reception gap establishes
zero measurable accumulation, assuming counter continuity.

A negative counter transition represents an unresolved
discontinuity and invalidates the calculation.

Accumulation rate represents the average accumulation
per hour over the requested analysis window, not
instantaneous intensity.

Observation count excludes the preceding baseline.

Constraints
-----------
Observations shall be normalized and deduplicated.

Counter values must be finite, nonnegative and numeric.

Contributing observations must use consistent units.

Counter continuity is assumed unless a negative
transition is detected.

Design Decisions
----------------
Decimal arithmetic is used internally to avoid binary
floating-point accumulation artifacts.

Expected reception cadence and tolerance are supplied
by the caller rather than embedded in the algorithm.

The existing analytical result contract is retained.

POC Limitations
---------------
Counter reset and rollover behavior remain unresolved.

An undetected reset followed by sufficient accumulation
could conceal a counter discontinuity.

Reception gap detection is approximate because residual
RF duplicates and cadence variation may exist.

Temporal uncertainty is represented through result
status rather than detailed uncertainty metadata.

A trailing reception gap produces a stale-data result,
even though subsequent observations may recover the
accumulation.

Migration Considerations
------------------------
Formal ingestion should derive accumulation events while
preserving the original cumulative counter observations.

Derived events should retain preceding and current
observation timestamps, nominal reception cadence
and effective temporal resolution.

Formal counter processing should establish continuity
epochs and device-specific reset and rollover semantics.

Working and historical archives should preserve
accumulated quantities and temporal attribution
uncertainty during resolution reduction.

Future analytical contracts should distinguish
validity, completeness, effective resolution and
data quality.
"""

from collections.abc import Sequence
from datetime import datetime, timezone
from decimal import Decimal

from analysis_models import (
    AnalysisQuery,
    AnalysisResult,
    AnalysisStatus,
)
from observations import Observation


SUPPORTED_OPERATIONS = frozenset({
    "accumulation",
    "accumulation_rate",
})


def analyze_counter(
    query: AnalysisQuery,
    observations: Sequence[Observation],
    *,
    expected_interval_seconds: float,
    tolerance_seconds: float = 5.0,
    calculated_at: datetime | None = None,
) -> AnalysisResult:
    """
    Calculate accumulation or average accumulation rate.

    A preceding baseline is required. Reception gaps
    are evaluated relative to the expected measurement
    cadence and the requested analytical boundaries.
    """

    if expected_interval_seconds <= 0:
        raise ValueError(
            "Expected interval must be positive"
        )

    if tolerance_seconds < 0:
        raise ValueError(
            "Cadence tolerance cannot be negative"
        )

    maximum_interval = (
        expected_interval_seconds + tolerance_seconds
    )

    if calculated_at is None:
        calculated_at = datetime.now(timezone.utc)

    if calculated_at.utcoffset() is None:
        raise ValueError(
            "Calculation timestamp must be timezone-aware"
        )

    calculated_at = calculated_at.astimezone(timezone.utc)

    start = query.start.astimezone(timezone.utc)
    end = query.end.astimezone(timezone.utc)

    baseline: Observation | None = None
    contributing: list[Observation] = []

    def make_result(
        status: AnalysisStatus,
        value: Decimal | None = None,
        unit: str = "",
    ) -> AnalysisResult:
        """Construct the common analytical result."""

        return AnalysisResult(
            sensor_id=query.sensor_id,
            measurement_id=query.measurement_id,
            analysis_id=query.analysis_id,
            value=float(value) if value is not None else None,
            unit=unit,
            window_start=start,
            window_end=end,
            calculated_at=calculated_at,
            observation_count=len(contributing),
            status=status,
            first_observed_at=(
                contributing[0].observed_at
                if contributing
                else None
            ),
            last_observed_at=(
                contributing[-1].observed_at
                if contributing
                else None
            ),
        )

    if query.analysis_id not in SUPPORTED_OPERATIONS:
        return make_result(
            AnalysisStatus.NOT_APPLICABLE
        )

    for observation in observations:

        if observation.sensor_id != query.sensor_id:
            continue

        if observation.measurement_id != query.measurement_id:
            continue

        if observation.observed_at >= end:
            continue

        if observation.observed_at < start:

            if (
                baseline is None
                or observation.observed_at
                    > baseline.observed_at
            ):
                baseline = observation

        else:
            contributing.append(observation)

    contributing.sort(
        key=lambda observation: observation.observed_at
    )

    if baseline is None or not contributing:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA
        )

    series = [baseline, *contributing]

    units = {
        observation.unit
        for observation in series
    }

    if len(units) != 1:
        return make_result(
            AnalysisStatus.INVALID_DATA
        )

    unit = baseline.unit

    result_unit = (
        f"{unit}/hr"
        if query.analysis_id == "accumulation_rate"
        else unit
    )

    values: list[Decimal] = []

    for observation in series:

        value = observation.value

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
        ):
            return make_result(
                AnalysisStatus.INVALID_DATA,
                unit=result_unit,
            )

        decimal_value = Decimal(str(value))

        if (
            not decimal_value.is_finite()
            or decimal_value < 0
        ):
            return make_result(
                AnalysisStatus.INVALID_DATA,
                unit=result_unit,
            )

        values.append(decimal_value)

    accumulation = Decimal("0")
    boundary_uncertain = False

    for index in range(1, len(series)):

        previous = series[index - 1]
        current = series[index]

        increment = values[index] - values[index - 1]

        if increment < 0:
            return make_result(
                AnalysisStatus.INVALID_DATA,
                unit=result_unit,
            )

        interval = (
            current.observed_at - previous.observed_at
        ).total_seconds()

        if interval <= 0:
            return make_result(
                AnalysisStatus.INVALID_DATA,
                unit=result_unit,
            )

        # A positive increment following missed receptions
        # cannot be assigned reliably when its supporting
        # observation interval crosses the window start.

        if (
            index == 1
            and increment > 0
            and interval > maximum_interval
        ):
            boundary_uncertain = True

        accumulation += increment

    if boundary_uncertain:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA,
            unit=result_unit,
        )

    # Without a sufficiently recent counter observation,
    # the accumulation through the requested window end
    # cannot yet be established.

    latest_age = (
        end - contributing[-1].observed_at
    ).total_seconds()

    if latest_age > maximum_interval:
        return make_result(
            AnalysisStatus.STALE_DATA,
            unit=result_unit,
        )

    if query.analysis_id == "accumulation_rate":

        duration_seconds = Decimal(
            str((end - start).total_seconds())
        )

        accumulation = (
            accumulation * Decimal("3600")
            / duration_seconds
        )

    return make_result(
        AnalysisStatus.VALID,
        value=accumulation,
        unit=result_unit,
    )
