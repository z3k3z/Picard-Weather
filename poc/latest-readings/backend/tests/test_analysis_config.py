"""
Picard Weather - Analytical Configuration Verification

Role
----
Verify analytical workload configuration and its
relationship to registered sensor capabilities.

Verification Requirements
-------------------------
- Identify applicable scalar analytical targets.
- Identify applicable trend analytical targets.
- Identify sensors supporting reception analysis.
- Preserve configured analytical reporting windows.
- Preserve nominal sensor transmission cadences.
- Establish complete historical retrieval requirements.
- Prevent duplicate analytical targets.
- Exclude deferred cumulative counter analytics.
- Verify the default analytical refresh interval.

Semantics
---------
Analytical applicability is determined by registered
measurement identifiers and units.

Configured analytical targets do not depend on the
availability of received observations.

Reporting windows and refresh intervals represent
independent configuration parameters.

Constraints
-----------
Tests shall be deterministic and independent of
acquisition archives, system time and running services.

Scope Boundaries
----------------
These tests verify configuration, not analytical
execution, scheduling or measurement correctness.

POC Limitations
---------------
Some tests intentionally establish regression
protection for the current sensor inventory and
analytical workload.

Intentional changes to the configured workload may
require corresponding test fixture updates.

Nominal transmission cadences and analytical thresholds
are not empirically validated by these tests.

Migration Considerations
------------------------
Formal configuration verification should address
declarative metadata, configuration validation,
versioning and controlled runtime changes.
"""

import math

import pytest

from analysis_config import (
    DEFAULT_REFRESH_INTERVAL_SECONDS,
    SCALAR_WINDOW_SECONDS,
    SCALAR_OPERATIONS,
    SCALAR_MEASUREMENT_TYPES,
    SENSOR_CADENCES,
    RECEPTION_WINDOW_SECONDS,
    RECEPTION_OPERATIONS,
    get_scalar_targets,
    get_trend_targets,
    get_reception_targets,
    get_environmental_measurement_ids,
    get_maximum_window_seconds,
)

from sensors import SENSOR_REGISTRY
from trend_analysis import TREND_CONFIGURATIONS


EXPECTED_ENVIRONMENTAL_TARGETS = {
    ("WS02", "temperature", "F"),
    ("WS02", "humidity", "%"),
    ("WS02", "wind_speed", "km/h"),
    ("WS04", "temperature", "F"),
    ("WS04", "humidity", "%"),
}


def target_identities(targets):
    """Represent analytical targets by semantic identity."""

    return {
        (
            target.sensor_id,
            target.measurement_id,
            target.unit,
        )
        for target in targets
    }


def test_scalar_targets():

    assert target_identities(
        get_scalar_targets()
    ) == EXPECTED_ENVIRONMENTAL_TARGETS


def test_trend_targets():

    assert target_identities(
        get_trend_targets()
    ) == EXPECTED_ENVIRONMENTAL_TARGETS


def test_reception_targets():

    assert set(get_reception_targets()) == {
        "WS02",
        "WS04",
    }


@pytest.mark.parametrize(
    "get_targets",
    [
        get_scalar_targets,
        get_trend_targets,
    ],
)
def test_unique_environmental_targets(get_targets):

    targets = get_targets()

    assert len(targets) == len(
        target_identities(targets)
    )


def test_unique_reception_targets():

    targets = get_reception_targets()

    assert len(targets) == len(set(targets))


@pytest.mark.parametrize(
    "get_targets",
    [
        get_scalar_targets,
        get_trend_targets,
    ],
)
def test_targets_exist_in_sensor_registry(get_targets):

    registered = {
        (
            sensor.sensor_id,
            measurement.measurement_id,
            measurement.unit,
        )
        for sensor in SENSOR_REGISTRY
        for measurement in sensor.measurements
    }

    assert target_identities(
        get_targets()
    ) <= registered


def test_scalar_applicability():

    for target in get_scalar_targets():

        assert (
            target.measurement_id,
            target.unit,
        ) in SCALAR_MEASUREMENT_TYPES


def test_trend_applicability():

    for target in get_trend_targets():

        assert (
            target.measurement_id,
            target.unit,
        ) in TREND_CONFIGURATIONS


def test_reception_cadences_reference_registered_sensors():

    registered = {
        sensor.sensor_id
        for sensor in SENSOR_REGISTRY
    }

    assert set(SENSOR_CADENCES) <= registered


@pytest.mark.parametrize(
    "sensor_id,expected",
    [
        ("WS02", 18.75),
        ("WS04", 16.0),
    ],
)
def test_nominal_sensor_cadence(sensor_id, expected):

    cadence = SENSOR_CADENCES[sensor_id]

    assert math.isfinite(cadence)
    assert cadence > 0
    assert cadence == expected


def test_scalar_operations():

    assert SCALAR_OPERATIONS == (
        "minimum",
        "maximum",
    )


def test_reception_operations():

    assert set(RECEPTION_OPERATIONS) == {
        "expected_transmission_interval",
        "expected_transmission_count",
        "received_transmission_count",
        "reception_reliability",
        "mean_reception_interval",
        "maximum_reception_gap",
    }

    assert len(RECEPTION_OPERATIONS) == 6


def test_scalar_window():

    assert SCALAR_WINDOW_SECONDS == 86400


def test_reception_windows():

    assert RECEPTION_WINDOW_SECONDS == (
        600,
        86400,
    )


def test_environmental_retrieval_requirements():

    assert get_environmental_measurement_ids() == (
        frozenset({
            "temperature",
            "humidity",
            "wind_speed",
        })
    )


def test_maximum_retrieval_window():

    maximum = get_maximum_window_seconds()

    assert maximum == 86400

    assert maximum >= SCALAR_WINDOW_SECONDS

    assert all(
        maximum >= window
        for window in RECEPTION_WINDOW_SECONDS
    )

    assert all(
        maximum >= TREND_CONFIGURATIONS[
            (target.measurement_id, target.unit)
        ].window_seconds
        for target in get_trend_targets()
    )


def test_default_refresh_interval():

    assert DEFAULT_REFRESH_INTERVAL_SECONDS == 60


def test_deferred_measurements_excluded():

    excluded = {
        "rain_counter",
        "wind_direction",
        "battery_ok",
    }

    assert excluded.isdisjoint(
        get_environmental_measurement_ids()
    )


def test_complete_configured_workload():

    scalar_count = (
        len(get_scalar_targets())
        * len(SCALAR_OPERATIONS)
    )

    trend_count = len(get_trend_targets())

    reception_count = (
        len(get_reception_targets())
        * len(RECEPTION_WINDOW_SECONDS)
        * len(RECEPTION_OPERATIONS)
    )

    assert scalar_count == 10
    assert trend_count == 5
    assert reception_count == 24

    assert (
        scalar_count
        + trend_count
        + reception_count
    ) == 39
