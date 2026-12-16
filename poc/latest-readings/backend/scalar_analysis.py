"""
Picard Weather - Scalar Measurement Analysis

Role
----
Provide descriptive analytical operations for scalar
environmental measurements.

Responsibilities
----------------
- Calculate minimum and maximum observed values.
- Identify the observation associated with each extremum.
- Preserve analysis window and supporting observation context.
- Communicate analytical validity and availability.

Scope Boundaries
----------------
This module does not retrieve observations, identify sensors,
normalize units, manage persistence, schedule analytical
processing or expose public API endpoints.

The caller is responsible for determining whether scalar
analysis is appropriate for a particular measurement type.

Requirements
------------
- Operate independently of the observation storage technology.
- Support arbitrary sensor and measurement identities.
- Exclude observations outside the requested analysis window.
- Exclude preceding baseline observations.
- Exclude boolean and non-numeric values.
- Exclude non-finite numeric values.
- Reject inconsistent measurement units.
- Preserve the timestamp of the selected extremum.

Semantics
---------
Supported analytical operations are minimum and maximum.

Analysis windows are start-inclusive and end-exclusive.

Minimum and maximum represent extrema among received
observations, not necessarily the absolute physical extrema
that occurred during the requested period.

When multiple observations share an extremum value,
the earliest occurrence is selected.

Observation count represents unique contributing
in-window observations.

A single valid observation is sufficient to establish
an observed minimum or maximum.

A valid result does not imply complete temporal coverage.

Missing observations are not interpolated.

Constraints
-----------
Input observations shall have timezone-aware timestamps.

The observation provider is responsible for normalization
and deduplication.

Contributing observations must use consistent units.

Scalar operations are not necessarily appropriate for
circular measurements, cumulative counters or discrete
measurement states.

Design Decisions
----------------
Minimum and maximum share a common implementation because
their input validation and result semantics are identical.

Analytical validity is communicated through AnalysisStatus
rather than special numerical values.

No fixed minimum observation count or freshness threshold
is imposed on scalar extrema.

POC Limitations
---------------
Temporal coverage is represented through observation count
and first and last contributing observation timestamps.

No explicit measurement category registry is implemented.

No unit conversion is performed during analysis.

The implementation operates on materialized observations
rather than streamed or pre-aggregated data.

Migration Considerations
------------------------
Formal implementation should support extrema calculated
from age-dependent working archive resolutions and
historical archive summaries.

Aggregated observations must preserve original extrema
and their timestamps to avoid loss of significant events.

Coverage, effective resolution and aggregation provenance
should accompany analytical results.

Analytical algorithms should remain independent of archive
schemas and persistence technologies.
"""

import math

from collections.abc import Sequence
from datetime import datetime, timezone

from analysis_models import (
    AnalysisQuery,
    AnalysisResult,
    AnalysisStatus,
)
from observations import Observation


SUPPORTED_OPERATIONS = frozenset({
    "minimum",
    "maximum",
})


def analyze_scalar(
    query: AnalysisQuery,
    observations: Sequence[Observation],
    *,
    calculated_at: datetime | None = None,
) -> AnalysisResult:
    """
    Calculate a scalar extremum within the requested window.

    Input observations may include other sensors, other
    measurements and observations outside the query window.

    These are excluded from the calculation.

    Input observations are expected to have been normalized
    and deduplicated by the observation provider.
    """

    if calculated_at is None:
        calculated_at = datetime.now(timezone.utc)

    if calculated_at.utcoffset() is None:
        raise ValueError(
            "Calculation timestamp must be timezone-aware"
        )

    calculated_at = calculated_at.astimezone(timezone.utc)

    contributing: list[Observation] = []

    def make_result(
        status: AnalysisStatus,
        selected: Observation | None = None,
        unit: str = "",
    ) -> AnalysisResult:
        """Construct a result with consistent temporal context."""

        return AnalysisResult(
            sensor_id=query.sensor_id,
            measurement_id=query.measurement_id,
            analysis_id=query.analysis_id,
            value=(
                selected.value
                if selected is not None
                else None
            ),
            unit=unit,
            window_start=query.start.astimezone(timezone.utc),
            window_end=query.end.astimezone(timezone.utc),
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
            result_observed_at=(
                selected.observed_at
                if selected is not None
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

        if not (
            query.start <= observation.observed_at < query.end
        ):
            continue

        value = observation.value

        # Python treats bool as a subclass of int.
        # Explicit exclusion prevents discrete states from
        # inadvertently participating in scalar analysis.

        if isinstance(value, bool):
            continue

        if not isinstance(value, (int, float)):
            continue

        if isinstance(value, float) and not math.isfinite(value):
            continue

        contributing.append(observation)

    if not contributing:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA
        )

    contributing.sort(
        key=lambda observation: observation.observed_at
    )

    units = {
        observation.unit
        for observation in contributing
    }

    if len(units) != 1:
        return make_result(
            AnalysisStatus.INVALID_DATA
        )

    unit = contributing[0].unit

    # Python min/max retain the first matching item when
    # values are equal. Chronological sorting therefore
    # implements our earliest-occurrence policy.

    if query.analysis_id == "minimum":
        selected = min(
            contributing,
            key=lambda observation: observation.value,
        )
    else:
        selected = max(
            contributing,
            key=lambda observation: observation.value,
        )

    return make_result(
        AnalysisStatus.VALID,
        selected=selected,
        unit=unit,
    )
