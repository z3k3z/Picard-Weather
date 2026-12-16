"""
Picard Weather - Measurement Trend Analysis

Role
----
Classify the recent variability and directional behavior
of normalized scalar environmental measurements.

Responsibilities
----------------
- Evaluate measurement range.
- Evaluate directional consistency.
- Compare earlier and recent rates of change.
- Determine trend classification.
- Evaluate observation sufficiency and freshness.
- Return common analytical results.

Scope Boundaries
----------------
This module does not retrieve observations, identify
physical sensors, normalize units, schedule analysis,
manage persistence or render trend indicators.

Trend classifications describe observed behavior.
They do not predict future measurement values.

Requirements
------------
- Support measurement-specific classification parameters.
- Remain independent of sensor identity.
- Account for irregular observation intervals.
- Exclude observations outside the analysis window.
- Reject insufficient or stale observation histories.
- Exclude unsupported measurement types.
- Preserve behavioral equivalence with the original
  frontend classifier for equivalent input observations.

Semantics
---------
Stable indicates that the observed range remains within
the configured stable variation band.

Transitioning indicates sufficiently consistent directional
movement without substantial evidence of deceleration.

Plateauing indicates directional movement whose recent
rate has diminished relative to its earlier rate.

Variable indicates meaningful variation without sufficient
directional consistency.

Directional consistency is the absolute net change divided
by the sum of absolute consecutive observation changes.

Rates of change are calculated using actual elapsed time.

The midpoint observation is selected by proximity to the
temporal midpoint of the contributing observations.

Analysis validity is independent of trend classification.
Unavailable classifications are represented by result
status rather than a trend value.

Freshness is evaluated relative to the analysis window end.

Constraints
-----------
Input observations are normalized and deduplicated.

Contributing observations must use consistent units.

Only supported measurement and unit combinations may
participate in trend analysis.

Circular measurements, cumulative counters and discrete
states require different analytical methods.

Design Decisions
----------------
Classification parameters are separated from the algorithm
and keyed by measurement identifier and unit.

The initial algorithm and parameters are ported from the
validated frontend POC.

The requested analysis window determines the temporal
scope. Configured window durations are defaults for
future analysis orchestration.

The backend may receive more complete observation histories
than the former browser-based implementation.

POC Limitations
---------------
Classification thresholds are provisional.

No smoothing, regression, predictive modeling or explicit
measurement uncertainty model is implemented.

Interior observation gaps are not independently evaluated
when assessing observation sufficiency.

Minor recent reversals may prevent plateau classification.

The algorithm operates on materialized observations.

Migration Considerations
------------------------
Formal implementation should address configuration
management, algorithm versioning, measurement resolution,
data coverage, quality indicators and empirical calibration.

Age-dependent data aggregation may affect directional
consistency and rate-of-change calculations.

Trend analysis should remain independent of working
archive and historical archive persistence schemas.
"""

import math

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum

from analysis_models import (
    AnalysisQuery,
    AnalysisResult,
    AnalysisStatus,
)
from observations import Observation


class Trend(StrEnum):
    """Supported classifications of observed behavior."""

    STABLE = "stable"
    PLATEAUING_UP = "plateauing_up"
    PLATEAUING_DOWN = "plateauing_down"
    TRANSITIONING_UP = "transitioning_up"
    TRANSITIONING_DOWN = "transitioning_down"
    VARIABLE = "variable"


@dataclass(frozen=True, slots=True)
class TrendConfiguration:
    """Provisional measurement-specific classification rules."""

    window_seconds: int
    stable_range: float
    minimum_observations: int
    minimum_span_seconds: int
    maximum_age_seconds: int
    directional_consistency: float
    plateau_ratio: float


TREND_CONFIGURATIONS = {
    ("temperature", "F"): TrendConfiguration(
        window_seconds=600,
        stable_range=0.5,
        minimum_observations=6,
        minimum_span_seconds=180,
        maximum_age_seconds=180,
        directional_consistency=0.7,
        plateau_ratio=0.4,
    ),
    ("humidity", "%"): TrendConfiguration(
        window_seconds=600,
        stable_range=2,
        minimum_observations=6,
        minimum_span_seconds=180,
        maximum_age_seconds=180,
        directional_consistency=0.7,
        plateau_ratio=0.4,
    ),
    ("wind_speed", "km/h"): TrendConfiguration(
        window_seconds=300,
        stable_range=1.609344,
        minimum_observations=6,
        minimum_span_seconds=120,
        maximum_age_seconds=120,
        directional_consistency=0.7,
        plateau_ratio=0.4,
    ),
}


def analyze_trend(
    query: AnalysisQuery,
    observations: Sequence[Observation],
    *,
    calculated_at: datetime | None = None,
) -> AnalysisResult:
    """
    Classify measurement behavior within the query window.

    Observations are expected to be normalized and
    deduplicated by the retrieval provider.

    Unsupported operations and measurements produce
    NOT_APPLICABLE results.

    Unavailable classifications have null values.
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
        trend: Trend | None = None,
    ) -> AnalysisResult:
        """Construct a classification result and its context."""

        return AnalysisResult(
            sensor_id=query.sensor_id,
            measurement_id=query.measurement_id,
            analysis_id=query.analysis_id,
            value=trend.value if trend is not None else None,
            unit="",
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
        )

    supported_measurements = {
        measurement_id
        for measurement_id, unit in TREND_CONFIGURATIONS
    }

    if (
        query.analysis_id != "trend"
        or query.measurement_id not in supported_measurements
    ):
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

    config = TREND_CONFIGURATIONS.get(
        (query.measurement_id, unit)
    )

    if config is None:
        return make_result(
            AnalysisStatus.NOT_APPLICABLE
        )

    if len(contributing) < config.minimum_observations:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA
        )

    first = contributing[0]
    last = contributing[-1]

    span = (
        last.observed_at - first.observed_at
    ).total_seconds()

    age = (
        query.end - last.observed_at
    ).total_seconds()

    if span < config.minimum_span_seconds:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA
        )

    if age > config.maximum_age_seconds:
        return make_result(
            AnalysisStatus.STALE_DATA
        )

    # Evaluate the overall variation band.

    values = [
        observation.value
        for observation in contributing
    ]

    variation = max(values) - min(values)

    if variation <= config.stable_range:
        return make_result(
            AnalysisStatus.VALID,
            Trend.STABLE,
        )

    # Evaluate directional consistency.

    net_change = last.value - first.value

    total_movement = sum(
        abs(current.value - previous.value)
        for previous, current in zip(
            contributing,
            contributing[1:],
        )
    )

    consistency = (
        abs(net_change) / total_movement
        if total_movement > 0
        else 0
    )

    if consistency < config.directional_consistency:
        return make_result(
            AnalysisStatus.VALID,
            Trend.VARIABLE,
        )

    direction = 1 if net_change > 0 else -1

    # Select the temporal midpoint rather than the
    # midpoint by observation count. Sensor reception
    # intervals may be irregular.

    midpoint_time = (
        first.observed_at
        + (last.observed_at - first.observed_at) / 2
    )

    midpoint = min(
        contributing[1:-1],
        key=lambda observation: abs(
            observation.observed_at - midpoint_time
        ),
    )

    early_duration = (
        midpoint.observed_at - first.observed_at
    ).total_seconds()

    recent_duration = (
        last.observed_at - midpoint.observed_at
    ).total_seconds()

    if early_duration <= 0 or recent_duration <= 0:
        return make_result(
            AnalysisStatus.INSUFFICIENT_DATA
        )

    early_rate = (
        midpoint.value - first.value
    ) / early_duration

    recent_rate = (
        last.value - midpoint.value
    ) / recent_duration

    plateauing = (
        early_rate * direction > 0
        and recent_rate * direction >= 0
        and abs(recent_rate)
            <= abs(early_rate) * config.plateau_ratio
    )

    if plateauing:
        trend = (
            Trend.PLATEAUING_UP
            if direction > 0
            else Trend.PLATEAUING_DOWN
        )
    else:
        trend = (
            Trend.TRANSITIONING_UP
            if direction > 0
            else Trend.TRANSITIONING_DOWN
        )

    return make_result(
        AnalysisStatus.VALID,
        trend,
    )
