"""
Picard Weather - Sensor Reception Analysis

Role
----
Characterize observed end-to-end sensor reception
performance using consolidated reception events.

Responsibilities
----------------
- Estimate expected transmission counts.
- Determine received transmission counts.
- Calculate estimated reception reliability.
- Calculate reception interval statistics.
- Return results using common analytical contracts.

Scope Boundaries
----------------
This module does not retrieve raw messages, consolidate
redundant transmissions, evaluate RF signal strength,
identify causes of reception loss or manage persistence.

Requirements
------------
- Support configurable sensor transmission cadences.
- Support arbitrary analytical time windows.
- Count transmission events rather than measurements
  or individual redundant messages.
- Report zero reception when no events are received.
- Distinguish unavailable interval statistics from zero.
- Remain independent of the acquisition archive.

Semantics
---------
Expected transmission count is estimated from requested
window duration divided by nominal transmission cadence.

Received transmission count is the number of consolidated
reception events occurring within the requested window.

Reception reliability is the ratio of received events
to expected events, expressed as a percentage.

Reception reliability represents observed end-to-end
communication performance, not solely RF link quality.

Mean reception interval is the arithmetic mean of
intervals between consecutive received events.

Maximum reception gap is the longest interval between
consecutive received events within the requested window.

Interval statistics require at least two reception events.

Leading and trailing window gaps are not included in
the interval statistics.

Observation count represents the number of contributing
reception events.

Constraints
-----------
Reception events shall be consolidated and normalized.

Nominal transmission cadence must be finite and positive.

The caller supplies the expected transmission cadence.

The provisional sensor-level measurement identifier is
'reception'.

Design Decisions
----------------
Reception analysis reuses the common analytical contracts.

Expected transmission counts retain fractional values
because they are estimates derived from elapsed time.

Reliability is not capped at 100 percent. Values exceeding
100 percent may indicate inaccurate cadence configuration,
residual duplicate events or window-boundary effects.

Zero received events produces a valid zero-percent
reception result when retrieval has completed successfully.

POC Limitations
---------------
Acquisition downtime cannot be distinguished from
sensor transmission or RF reception failures.

Expected event counts assume continuous nominal sensor
operation throughout the requested interval.

Cadence configuration is provisional and based on
empirical observation.

No protocol-specific transmission type statistics
are calculated.

No RF signal quality statistics are calculated.

Migration Considerations
------------------------
Expected transmission cadence and redundancy semantics
should become declarative sensor metadata.

Formal reception analysis should incorporate acquisition
availability, receiver identity and transmission types.

Reception statistics should be preserved during
working archive resolution reduction and historical
archive aggregation.

Formal analytical contracts may distinguish sensor-level
health metrics from environmental measurement analytics.
"""

import math

from collections.abc import Sequence
from datetime import datetime, timezone
from statistics import mean

from analysis_models import (
    AnalysisQuery,
    AnalysisResult,
    AnalysisStatus,
)
from reception_provider import ReceptionEvent


SUPPORTED_OPERATIONS = frozenset({
    "expected_transmission_count",
    "received_transmission_count",
    "reception_reliability",
    "mean_reception_interval",
    "maximum_reception_gap",
    "expected_transmission_interval",
})


def analyze_reception(
    query: AnalysisQuery,
    events: Sequence[ReceptionEvent],
    *,
    expected_interval_seconds: float,
    calculated_at: datetime | None = None,
) -> AnalysisResult:
    """Calculate one sensor-level reception statistic."""

    if (
        not math.isfinite(expected_interval_seconds)
        or expected_interval_seconds <= 0
    ):
        raise ValueError(
            "Expected transmission interval must be "
            "finite and positive"
        )

    if calculated_at is None:
        calculated_at = datetime.now(timezone.utc)

    if calculated_at.utcoffset() is None:
        raise ValueError(
            "Calculation timestamp must be timezone-aware"
        )

    calculated_at = calculated_at.astimezone(
        timezone.utc
    )

    start = query.start.astimezone(timezone.utc)
    end = query.end.astimezone(timezone.utc)

    contributing = sorted(
        (
            event
            for event in events
            if (
                event.sensor_id == query.sensor_id
                and start <= event.observed_at < end
            )
        ),
        key=lambda event: event.observed_at,
    )

    def make_result(
        status: AnalysisStatus,
        value: int | float | None = None,
        unit: str = "",
        result_observed_at: datetime | None = None,
    ) -> AnalysisResult:

        return AnalysisResult(
            sensor_id=query.sensor_id,
            measurement_id=query.measurement_id,
            analysis_id=query.analysis_id,
            value=value,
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
            result_observed_at=result_observed_at,
        )

    operation = query.analysis_id

    if (
        query.measurement_id != "reception"
        or operation not in SUPPORTED_OPERATIONS
    ):
        return make_result(
            AnalysisStatus.NOT_APPLICABLE
        )

    duration_seconds = (
        end - start
    ).total_seconds()

    expected_count = (
        duration_seconds / expected_interval_seconds
    )

    received_count = len(contributing)

    if operation == "expected_transmission_interval":

        return make_result(
            AnalysisStatus.VALID,
            expected_interval_seconds,
            "s",
        )

    if operation == "expected_transmission_count":

        return make_result(
            AnalysisStatus.VALID,
            expected_count,
            "count",
        )

    if operation == "received_transmission_count":

        return make_result(
            AnalysisStatus.VALID,
            received_count,
            "count",
        )

    if operation == "reception_reliability":

        reliability = (
            received_count / expected_count * 100
        )

        return make_result(
            AnalysisStatus.VALID,
            reliability,
            "%",
        )

    if received_count < 2:

        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA,
            unit="s",
        )

    intervals = [
        (
            current.observed_at
            - previous.observed_at
        ).total_seconds()
        for previous, current in zip(
            contributing,
            contributing[1:],
        )
    ]

    if operation == "mean_reception_interval":

        return make_result(
            AnalysisStatus.VALID,
            mean(intervals),
            "s",
        )

    maximum_gap = max(intervals)

    # Associate the maximum gap with the reception event
    # that terminated it. Equal gaps retain the first
    # occurrence.

    gap_end = contributing[
        intervals.index(maximum_gap) + 1
    ].observed_at

    return make_result(
        AnalysisStatus.VALID,
        maximum_gap,
        "s",
        result_observed_at=gap_end,
    )
