"""
Picard Weather - Trend Classification Verification

Role
----
Verify environmental measurement trend classification
against documented analytical requirements and original
frontend POC behavior.

Verification Requirements
-------------------------
- Verify all six supported trend classifications.
- Preserve behavioral equivalence with the original
  TypeScript classifier for equivalent valid inputs.
- Enforce observation count and temporal span requirements.
- Enforce measurement-specific freshness requirements.
- Apply measurement-specific classification thresholds.
- Account for irregular observation intervals.
- Exclude observations outside the requested window.
- Exclude unsupported measurement values.
- Reject inconsistent measurement units.
- Preserve analytical result context.

Semantics
---------
Trend classification describes observed environmental
behavior rather than predicting future values.

Analytical validity is independent of classification.

Unavailable classifications are represented by null
values and appropriate analytical status identifiers.

Observation gaps do not automatically invalidate trend
classification when configured sufficiency and freshness
requirements remain satisfied.

Constraints
-----------
All observations and calculation timestamps are synthetic
and deterministic.

Tests do not depend on the production archive, acquisition
services, browser history or system clock.

Input observations are assumed to be normalized and
deduplicated.

Design Decisions
----------------
Original frontend regression scenarios are retained as
behavioral compatibility tests.

Backend-specific status identifiers and end-exclusive
analysis boundaries are tested independently.

POC Limitations
---------------
These tests verify deterministic algorithm behavior,
not the empirical suitability of classification thresholds.

No formal measurement uncertainty or temporal coverage
model is evaluated.

Migration Considerations
------------------------
Classification thresholds should eventually be calibrated
against representative environmental observation histories.

Regression fixtures should be retained when modifying
classification algorithms or introducing configurable
analytical resolution.
"""

from datetime import datetime, timedelta, timezone

import pytest

from analysis_models import (
    AnalysisQuery,
    AnalysisStatus,
)
from observations import Observation
from trend_analysis import (
    analyze_trend,
    TREND_CONFIGURATIONS,
)


END = datetime(
    2026, 12, 14, 17, 0,
    tzinfo=timezone.utc,
)

CALCULATED_AT = END + timedelta(seconds=1)


def make_history(
    values,
    interval_seconds=60,
    age_seconds=1,
    **overrides,
):
    """
    Construct observations at deterministic intervals.

    The final observation precedes the query end by one
    second by default, respecting the backend contract's
    exclusive end boundary.
    """

    last = END - timedelta(seconds=age_seconds)

    observations = []

    for index, value in enumerate(values):

        timestamp = last - timedelta(
            seconds=(
                len(values) - index - 1
            ) * interval_seconds
        )

        fields = {
            "sensor_id": "WS02",
            "measurement_id": "temperature",
            "value": value,
            "unit": "F",
            "observed_at": timestamp,
        }

        fields.update(overrides)

        observations.append(
            Observation(**fields)
        )

    return observations


def make_query(
    measurement_id="temperature",
    window_seconds=600,
    **overrides,
):
    """Construct a deterministic trend analysis query."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": measurement_id,
        "analysis_id": "trend",
        "start": END - timedelta(
            seconds=window_seconds
        ),
        "end": END,
    }

    fields.update(overrides)

    return AnalysisQuery(**fields)


def analyze(observations, **query_options):
    """Execute trend analysis using a fixed calculation time."""

    return analyze_trend(
        make_query(**query_options),
        observations,
        calculated_at=CALCULATED_AT,
    )


# ------------------------------------------------------
# Original frontend regression scenarios
# ------------------------------------------------------


@pytest.mark.parametrize(
    "values,expected",
    [
        (
            [70, 70.1, 70.2, 70.1, 70.3, 70.2, 70.1],
            "stable",
        ),
        (
            [70, 71, 71.8, 72.2, 72.4, 72.5, 72.6],
            "plateauing_up",
        ),
        (
            [73, 72, 71.2, 70.8, 70.6, 70.5, 70.4],
            "plateauing_down",
        ),
        (
            [70, 70.5, 71, 71.5, 72, 72.5, 73],
            "transitioning_up",
        ),
        (
            [73, 72.5, 72, 71.5, 71, 70.5, 70],
            "transitioning_down",
        ),
        (
            [70, 72, 70, 73, 71, 72, 70],
            "variable",
        ),
    ],
)
def test_frontend_classification_equivalence(
    values, expected
):

    result = analyze(make_history(values))

    assert result.status == AnalysisStatus.VALID
    assert result.value == expected
    assert result.observation_count == len(values)


def test_insufficient_observation_count():

    result = analyze(
        make_history([70, 71, 72])
    )

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None


def test_insufficient_observation_span():

    result = analyze(
        make_history(
            [70, 71, 72, 73, 74, 75],
            interval_seconds=15,
        )
    )

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None


def test_stale_observations():

    result = analyze(
        make_history(
            [70] * 7,
            age_seconds=240,
        )
    )

    assert result.status == AnalysisStatus.STALE_DATA
    assert result.value is None


def test_unsupported_measurement():

    result = analyze(
        make_history(
            [1, 1, 1, 2, 2, 3, 3],
            measurement_id="rain_counter",
            unit="in",
        ),
        measurement_id="rain_counter",
    )

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


def test_unsupported_measurement_unit():

    result = analyze(
        make_history(
            [20, 21, 22, 23, 24, 25],
            unit="C",
        )
    )

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


def test_wind_speed_stability():

    result = analyze(
        make_history(
            [5, 6, 5.5, 6.5, 5.2, 6],
            interval_seconds=30,
            measurement_id="wind_speed",
            unit="km/h",
        ),
        measurement_id="wind_speed",
        window_seconds=300,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"


# ------------------------------------------------------
# Backend-specific verification
# ------------------------------------------------------


def test_humidity_configuration():

    result = analyze(
        make_history(
            [80, 81, 82, 81, 80, 81, 82],
            measurement_id="humidity",
            unit="%",
        ),
        measurement_id="humidity",
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"


def test_stability_threshold_inclusive():

    result = analyze(
        make_history(
            [70, 70.5, 70, 70.5, 70, 70.5, 70]
        )
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"


def test_irregular_reception_intervals():

    # The measurement changes at a constant rate despite
    # unequal elapsed intervals between observations.

    offsets = [0, 30, 60, 240, 270, 360, 480]

    start = END - timedelta(seconds=481)

    observations = [
        Observation(
            sensor_id="WS02",
            measurement_id="temperature",
            value=70 + offset / 120,
            unit="F",
            observed_at=(
                start + timedelta(seconds=offset)
            ),
        )
        for offset in offsets
    ]

    result = analyze(observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == "transitioning_up"


def test_temporal_boundaries():

    start = END - timedelta(minutes=10)

    observations = make_history([70] * 7)

    observations.extend([
        Observation(
            "WS02",
            "temperature",
            100,
            "F",
            start - timedelta(seconds=1),
        ),
        Observation(
            "WS02",
            "temperature",
            70,
            "F",
            start,
        ),
        Observation(
            "WS02",
            "temperature",
            100,
            "F",
            END,
        ),
    ])

    result = analyze(observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"
    assert result.observation_count == 8
    assert result.first_observed_at == start


def test_identity_filtering():

    observations = make_history([70] * 7)

    observations.extend(
        make_history(
            [100, 110],
            sensor_id="WS04",
        )
    )

    observations.extend(
        make_history(
            [10, 20],
            measurement_id="humidity",
            unit="%",
        )
    )

    result = analyze(observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"
    assert result.observation_count == 7


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        "invalid",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_values_excluded(value):

    observations = make_history([70] * 7)

    observations.extend(
        make_history(
            [value],
            age_seconds=10,
        )
    )

    result = analyze(observations)

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"
    assert result.observation_count == 7


def test_inconsistent_units():

    observations = make_history([70] * 7)

    observations.extend(
        make_history(
            [21],
            age_seconds=10,
            unit="C",
        )
    )

    result = analyze(observations)

    assert result.status == AnalysisStatus.INVALID_DATA
    assert result.value is None


def test_empty_history():

    result = analyze([])

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None
    assert result.observation_count == 0


def test_unsupported_operation():

    result = analyze(
        make_history([70] * 7),
        analysis_id="prediction",
    )

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


def test_out_of_order_observations():

    observations = make_history(
        [70, 70.5, 71, 71.5, 72, 72.5, 73]
    )

    result = analyze(
        list(reversed(observations))
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "transitioning_up"


def test_minimum_span_boundary():

    result = analyze(
        make_history(
            [70] * 7,
            interval_seconds=30,
        )
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"


def test_maximum_age_boundary():

    result = analyze(
        make_history(
            [70] * 7,
            age_seconds=180,
        )
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == "stable"


def test_result_context():

    observations = make_history([70] * 7)

    result = analyze(observations)

    assert result.sensor_id == "WS02"
    assert result.measurement_id == "temperature"
    assert result.analysis_id == "trend"
    assert result.unit == ""

    assert result.window_start == (
        END - timedelta(minutes=10)
    )

    assert result.window_end == END
    assert result.calculated_at == CALCULATED_AT
    assert result.observation_count == 7

    assert result.first_observed_at == (
        observations[0].observed_at
    )

    assert result.last_observed_at == (
        observations[-1].observed_at
    )

    assert result.result_observed_at is None


def test_naive_calculation_timestamp_rejected():

    with pytest.raises(ValueError):

        analyze_trend(
            make_query(),
            make_history([70] * 7),
            calculated_at=CALCULATED_AT.replace(
                tzinfo=None
            ),
        )


@pytest.mark.parametrize(
    "measurement,unit,window,band,count,span,age",
    [
        ("temperature", "F", 600, 0.5, 6, 180, 180),
        ("humidity", "%", 600, 2, 6, 180, 180),
        ("wind_speed", "km/h", 300, 1.609344, 6, 120, 120),
    ],
)
def test_configuration_parameters(
    measurement,
    unit,
    window,
    band,
    count,
    span,
    age,
):

    config = TREND_CONFIGURATIONS[
        (measurement, unit)
    ]

    assert config.window_seconds == window
    assert config.stable_range == band
    assert config.minimum_observations == count
    assert config.minimum_span_seconds == span
    assert config.maximum_age_seconds == age
    assert config.directional_consistency == 0.7
    assert config.plateau_ratio == 0.4
