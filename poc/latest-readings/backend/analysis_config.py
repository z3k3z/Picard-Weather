"""
Picard Weather - Analytical Workload Configuration

Role
----
Define the analytical workload and operational parameters
for the backend analytical subsystem.

Responsibilities
----------------
- Establish applicable environmental measurements.
- Establish supported analytical operations.
- Define analytical reporting windows.
- Define nominal sensor transmission cadences.
- Define the default analytical refresh interval.
- Derive analytical targets from the sensor registry.

Scope Boundaries
----------------
This module does not retrieve observations, execute
analytical operations, schedule processing, manage
cached results or expose public API endpoints.

Requirements
------------
- Provide a common configuration source for analytical
  orchestration and performance benchmarking.
- Avoid duplicating environmental sensor inventories.
- Support measurement-specific analytical applicability.
- Support multiple analytical reporting windows.
- Support sensor-specific transmission cadences.
- Separate analytical workload configuration from
  analytical implementation.

Semantics
---------
An analytical target identifies a registered sensor
and measurement combination eligible for analysis.

Reporting windows define requested analytical periods
and do not imply complete observation coverage.

Nominal transmission cadences represent empirically
established expected sensor transmission intervals.

The analytical refresh interval determines how frequently
the analytical dataset should be regenerated. It is
independent of individual analytical reporting windows
and client polling intervals.

Constraints
-----------
All configured durations and transmission cadences
must be positive.

Measurement identifiers and units must be consistent
with the sensor registry and analytical implementations.

Reception analytics require an explicitly configured
nominal transmission cadence.

Design Decisions
----------------
Environmental analytical targets are derived from the
existing sensor registry.

Scalar applicability is restricted to explicitly
identified measurement and unit combinations.

Trend applicability and reporting durations are derived
from the existing trend classification configuration.

Reception cadence configuration remains separate from
the sensor registry during the POC.

A 60-second default analytical refresh interval is
supported by the A07 performance characterization.

POC Limitations
---------------
Configuration is defined in Python rather than an
external configuration repository.

No runtime configuration editing is supported.

Configuration validation is limited.

Analytical applicability is determined by measurement
identifiers and units rather than a formal measurement
category model.

Cumulative counter analytics are intentionally excluded.

Migration Considerations
------------------------
Formal engineering should establish declarative metadata
for sensor capabilities, measurement categories,
transmission characteristics and applicable analytical
operations.

Analytical workload configuration should eventually
support independently configurable reporting windows,
refresh schedules and analytical policies.

Configuration management should address validation,
versioning, provenance and controlled runtime changes.

Future analytical policies may include resolution
fallback, data quality requirements and temporal
coverage constraints.
"""

from dataclasses import dataclass

from sensors import SENSOR_REGISTRY
from trend_analysis import TREND_CONFIGURATIONS


DEFAULT_REFRESH_INTERVAL_SECONDS = 60

SCALAR_WINDOW_SECONDS = 86400

SCALAR_OPERATIONS = (
    "minimum",
    "maximum",
)

SCALAR_MEASUREMENT_TYPES = frozenset({
    ("temperature", "F"),
    ("humidity", "%"),
    ("wind_speed", "km/h"),
})

SENSOR_CADENCES = {
    "WS02": 18.75,
    "WS04": 16.0,
}

RECEPTION_WINDOW_SECONDS = (
    600,
    86400,
)

RECEPTION_OPERATIONS = (
    "expected_transmission_interval",
    "expected_transmission_count",
    "received_transmission_count",
    "reception_reliability",
    "mean_reception_interval",
    "maximum_reception_gap",
)


@dataclass(frozen=True, slots=True)
class AnalysisTarget:
    """Identify a registered environmental measurement."""

    sensor_id: str
    measurement_id: str
    unit: str


def get_scalar_targets() -> tuple[AnalysisTarget, ...]:
    """Identify registered measurements eligible for extrema."""

    return tuple(
        AnalysisTarget(
            sensor_id=sensor.sensor_id,
            measurement_id=measurement.measurement_id,
            unit=measurement.unit,
        )
        for sensor in SENSOR_REGISTRY
        for measurement in sensor.measurements
        if (
            measurement.measurement_id,
            measurement.unit,
        ) in SCALAR_MEASUREMENT_TYPES
    )


def get_trend_targets() -> tuple[AnalysisTarget, ...]:
    """Identify registered measurements supporting trends."""

    return tuple(
        AnalysisTarget(
            sensor_id=sensor.sensor_id,
            measurement_id=measurement.measurement_id,
            unit=measurement.unit,
        )
        for sensor in SENSOR_REGISTRY
        for measurement in sensor.measurements
        if (
            measurement.measurement_id,
            measurement.unit,
        ) in TREND_CONFIGURATIONS
    )


def get_reception_targets() -> tuple[str, ...]:
    """Identify registered sensors with configured cadences."""

    return tuple(
        sensor.sensor_id
        for sensor in SENSOR_REGISTRY
        if sensor.sensor_id in SENSOR_CADENCES
    )


def get_environmental_measurement_ids() -> frozenset[str]:
    """
    Identify measurements required by environmental analytics.

    The union permits scalar and trend operations to share
    a single observation retrieval.
    """

    return frozenset(
        target.measurement_id
        for target in (
            *get_scalar_targets(),
            *get_trend_targets(),
        )
    )


def get_maximum_window_seconds() -> int:
    """
    Determine the longest configured analytical window.

    This establishes the maximum historical retrieval
    period required by a complete analytical refresh.
    """

    return max(
        SCALAR_WINDOW_SECONDS,
        *RECEPTION_WINDOW_SECONDS,
        *(
            TREND_CONFIGURATIONS[
                (target.measurement_id, target.unit)
            ].window_seconds
            for target in get_trend_targets()
        ),
    )
