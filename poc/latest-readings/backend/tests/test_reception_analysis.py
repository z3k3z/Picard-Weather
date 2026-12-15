"""
Picard Weather - Reception Analysis Verification

Role
----
Verify sensor reception statistics against documented
analytical and operational requirements.

Verification Requirements
-------------------------
- Calculate expected and received transmission counts.
- Calculate estimated reception reliability.
- Calculate mean reception intervals and maximum gaps.
- Preserve the timestamp associated with the maximum gap.
- Enforce sensor identity and temporal boundaries.
- Support multiple analytical windows over shared events.
- Distinguish zero reception from unavailable statistics.
- Reject invalid transmission cadence configurations.
- Preserve analytical result context.

Semantics
---------
Reception statistics characterize observed end-to-end
sensor communication performance.

Expected transmission counts are estimates derived from
window duration and nominal transmission cadence.

Received transmission counts represent consolidated
transmission events, not individual raw RF messages.

Interval statistics describe intervals between received
events and exclude leading and trailing window gaps.

Zero reception is a valid operational result.

Reliability exceeding 100 percent is retained as possible
evidence of cadence or event identification deficiencies.

Constraints
-----------
All reception events and calculation timestamps are
synthetic and deterministic.

Tests do not access the production archive, RF hardware,
acquisition services or system clock.

Input events are assumed to have been consolidated
and normalized by the reception provider.

Scope Boundaries
----------------
These tests do not verify raw message parsing,
transmission grouping, RF signal characteristics or
the empirical accuracy of configured sensor cadences.

POC Limitations
---------------
Acquisition downtime cannot be distinguished from
sensor transmission failures or RF reception loss.

Expected transmission counts assume continuous nominal
sensor operation throughout the requested window.

Migration Considerations
------------------------
Reception analytical requirements should remain applicable
when reception events migrate to the formal working archive.

Historical summaries must preserve received and expected
transmission counts and sufficient interval information
to support meaningful aggregation.

Formal verification should incorporate acquisition
availability and distributed receiver semantics.
"""

from datetime import datetime, timedelta, timezone

import pytest

from analysis_models import (
    AnalysisQuery,
    AnalysisStatus,
)
from reception_provider import ReceptionEvent
from reception_analysis import analyze_reception


START = datetime(
    2026, 12, 15, 0, 0,
    tzinfo=timezone.utc,
)

END = START + timedelta(minutes=10)

CALCULATED_AT = END + timedelta(seconds=1)


def make_event(offset_seconds, **overrides):
    """Construct a deterministic consolidated reception event."""

    fields = {
        "sensor_id": "WS02",
        "observed_at": (
            START + timedelta(seconds=offset_seconds)
        ),
        "message_count": 3,
    }

    fields.update(overrides)

    return ReceptionEvent(**fields)


def make_query(operation, **overrides):
    """Construct a deterministic reception analysis query."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "reception",
        "analysis_id": operation,
        "start": START,
        "end": END,
    }

    fields.update(overrides)

    return AnalysisQuery(**fields)


def analyze(
    operation,
    events,
    *,
    cadence=18.75,
    **query_overrides,
):
    """Execute reception analysis with a fixed calculation time."""

    return analyze_reception(
        make_query(operation, **query_overrides),
        events,
        expected_interval_seconds=cadence,
        calculated_at=CALCULATED_AT,
    )


@pytest.mark.parametrize(
    "cadence,expected",
    [
        (18.75, 32),
        (16.0, 37.5),
    ],
)
def test_expected_transmission_count(cadence, expected):

    result = analyze(
        "expected_transmission_count",
        [],
        cadence=cadence,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == pytest.approx(expected)
    assert result.unit == "count"


def test_expected_transmission_interval():

    result = analyze(
        "expected_transmission_interval",
        [],
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == 18.75
    assert result.unit == "s"


def test_received_transmission_count():

    events = [
        make_event(19, message_count=3),
        make_event(38, message_count=2),
        make_event(57, message_count=1),
    ]

    result = analyze(
        "received_transmission_count",
        events,
    )

    # Six raw messages represent only three events.

    assert result.status == AnalysisStatus.VALID
    assert result.value == 3
    assert result.observation_count == 3
    assert result.unit == "count"


@pytest.mark.parametrize(
    "received,expected",
    [
        (0, 0.0),
        (8, 25.0),
        (16, 50.0),
        (24, 75.0),
        (32, 100.0),
    ],
)
def test_reception_reliability(received, expected):

    events = [
        make_event(index * 18.75)
        for index in range(received)
    ]

    result = analyze(
        "reception_reliability",
        events,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == pytest.approx(expected)
    assert result.unit == "%"
    assert result.observation_count == received


def test_reliability_above_100_percent():

    # Do not conceal potential cadence or grouping errors
    # by artificially capping the calculated reliability.

    events = [
        make_event(index * 15)
        for index in range(40)
    ]

    result = analyze(
        "reception_reliability",
        events,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == pytest.approx(125.0)


def test_mean_reception_interval():

    events = [
        make_event(0),
        make_event(19),
        make_event(57),
        make_event(76),
    ]

    result = analyze(
        "mean_reception_interval",
        events,
    )

    # Consecutive intervals are 19, 38 and 19 seconds.

    assert result.status == AnalysisStatus.VALID
    assert result.value == pytest.approx(76 / 3)
    assert result.unit == "s"


def test_maximum_reception_gap():

    events = [
        make_event(0),
        make_event(19),
        make_event(94),
        make_event(113),
    ]

    result = analyze(
        "maximum_reception_gap",
        events,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == 75
    assert result.unit == "s"

    assert result.result_observed_at == (
        START + timedelta(seconds=94)
    )


def test_equal_maximum_gaps():

    events = [
        make_event(0),
        make_event(38),
        make_event(76),
    ]

    result = analyze(
        "maximum_reception_gap",
        events,
    )

    # Equal maximum gaps retain the first occurrence.

    assert result.value == 38

    assert result.result_observed_at == (
        START + timedelta(seconds=38)
    )


@pytest.mark.parametrize(
    "operation",
    [
        "mean_reception_interval",
        "maximum_reception_gap",
    ],
)
@pytest.mark.parametrize("received", [0, 1])
def test_insufficient_events_for_intervals(
    operation, received
):

    events = [
        make_event(index * 19)
        for index in range(received)
    ]

    result = analyze(operation, events)

    assert result.status == AnalysisStatus.INSUFFICIENT_DATA
    assert result.value is None
    assert result.observation_count == received
    assert result.unit == "s"


def test_zero_received_transmissions():

    result = analyze(
        "received_transmission_count",
        [],
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == 0
    assert result.observation_count == 0

    assert result.first_observed_at is None
    assert result.last_observed_at is None


def test_temporal_boundaries():

    events = [
        make_event(-1),
        make_event(0),
        make_event(300),
        make_event(599),
        make_event(600),
        make_event(601),
    ]

    result = analyze(
        "received_transmission_count",
        events,
    )

    assert result.value == 3
    assert result.observation_count == 3
    assert result.first_observed_at == START

    assert result.last_observed_at == (
        END - timedelta(seconds=1)
    )


def test_sensor_isolation():

    events = [
        make_event(19),
        make_event(38),
        make_event(16, sensor_id="WS04"),
        make_event(32, sensor_id="WS04"),
        make_event(48, sensor_id="WS04"),
    ]

    outdoor = analyze(
        "received_transmission_count",
        events,
    )

    greenhouse = analyze(
        "received_transmission_count",
        events,
        sensor_id="WS04",
        cadence=16.0,
    )

    assert outdoor.value == 2
    assert greenhouse.value == 3


def test_out_of_order_events():

    events = [
        make_event(94),
        make_event(0),
        make_event(19),
    ]

    result = analyze(
        "maximum_reception_gap",
        events,
    )

    assert result.status == AnalysisStatus.VALID
    assert result.value == 75


def test_multiple_analysis_windows():

    events = [
        make_event(60),
        make_event(180),
        make_event(360),
        make_event(540),
    ]

    full_window = analyze(
        "reception_reliability",
        events,
    )

    short_window = analyze(
        "reception_reliability",
        events,
        start=END - timedelta(minutes=5),
    )

    assert full_window.observation_count == 4
    assert short_window.observation_count == 2

    assert full_window.value == pytest.approx(12.5)
    assert short_window.value == pytest.approx(12.5)


@pytest.mark.parametrize(
    "operation",
    [
        "mean_reception_interval",
        "maximum_reception_gap",
    ],
)
def test_window_edge_gaps_excluded(operation):

    # Leading and trailing gaps are intentionally excluded
    # from statistics describing consecutive receptions.

    events = [
        make_event(300),
        make_event(319),
    ]

    result = analyze(operation, events)

    assert result.status == AnalysisStatus.VALID
    assert result.value == 19


def test_unsupported_operation():

    result = analyze(
        "signal_strength",
        [make_event(19)],
    )

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


def test_unsupported_measurement():

    result = analyze(
        "reception_reliability",
        [make_event(19)],
        measurement_id="temperature",
    )

    assert result.status == AnalysisStatus.NOT_APPLICABLE
    assert result.value is None


@pytest.mark.parametrize(
    "cadence",
    [
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_cadence_rejected(cadence):

    with pytest.raises(ValueError):

        analyze(
            "reception_reliability",
            [],
            cadence=cadence,
        )


def test_result_context():

    events = [
        make_event(19),
        make_event(38),
        make_event(57),
    ]

    result = analyze(
        "reception_reliability",
        events,
    )

    assert result.sensor_id == "WS02"
    assert result.measurement_id == "reception"
    assert result.analysis_id == "reception_reliability"

    assert result.window_start == START
    assert result.window_end == END
    assert result.calculated_at == CALCULATED_AT

    assert result.observation_count == 3
    assert result.first_observed_at == events[0].observed_at
    assert result.last_observed_at == events[-1].observed_at
    assert result.result_observed_at is None


def test_naive_calculation_timestamp_rejected():

    with pytest.raises(ValueError):

        analyze_reception(
            make_query("reception_reliability"),
            [],
            expected_interval_seconds=18.75,
            calculated_at=CALCULATED_AT.replace(
                tzinfo=None
            ),
        )


def test_calculation_timestamp_normalization():

    offset = timezone(timedelta(hours=-5))

    result = analyze_reception(
        make_query("reception_reliability"),
        [],
        expected_interval_seconds=18.75,
        calculated_at=CALCULATED_AT.astimezone(offset),
    )

    assert result.calculated_at == CALCULATED_AT
    assert result.calculated_at.tzinfo == timezone.utc
