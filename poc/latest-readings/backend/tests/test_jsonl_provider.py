"""
Picard Weather - JSONL Observation Provider Verification

Role
----
Verify the environmental observation provider against
its documented retrieval and normalization requirements.

Verification Requirements
-------------------------
- Enforce temporal and identity filtering.
- Normalize measurements using the sensor registry.
- Consolidate redundant observation identities.
- Apply the documented duplicate conflict policy.
- Retrieve preceding baseline observations.
- Preserve chronological ordering.
- Support retrieval across UTC archive dates.
- Exclude malformed and unsupported records.
- Distinguish missing archives from empty archives.
- Preserve original acquisition data.

Constraints
-----------
All archive files are synthetic and reside within
temporary directories managed by pytest.

Tests do not access the production acquisition archive.

All timestamps and expected values are deterministic.

Scope Boundaries
----------------
These tests verify environmental observation retrieval,
not reception event identification or analytical behavior.

POC Limitations
---------------
Deduplication is based on observation identity and
timestamp rather than protocol-specific burst identity.

Concurrent archive writes and large-scale retrieval
performance require separate verification.

Migration Considerations
------------------------
Storage-independent retrieval requirements should remain
applicable to future working archive providers.

Storage-specific sanitation and deduplication tests may
migrate to the formal ingestion subsystem.
"""

import json

from datetime import datetime, timezone

import pytest

from jsonl_provider import JsonlObservationProvider
from observations import ObservationQuery


START = datetime(
    2026, 12, 15, 0, 0,
    tzinfo=timezone.utc,
)

END = datetime(
    2026, 12, 15, 1, 0,
    tzinfo=timezone.utc,
)


def outdoor_record(timestamp, **fields):
    """Construct a synthetic WS02 acquisition record."""

    return {
        "time": timestamp,
        "model": "Acurite-5n1",
        "id": 1534,
        "channel": "B",
        **fields,
    }


def greenhouse_record(timestamp, **fields):
    """Construct a synthetic WS04 acquisition record."""

    return {
        "time": timestamp,
        "model": "Acurite-Tower",
        "id": 10392,
        "channel": "C",
        **fields,
    }


def write_archive(directory, archive_date, records):
    """Write a synthetic daily JSONL acquisition file."""

    path = directory / f"{archive_date}.jsonl"

    with path.open("w", encoding="utf-8") as handle:

        for record in records:

            if isinstance(record, str):
                handle.write(record + "\n")
            else:
                handle.write(json.dumps(record) + "\n")

    return path


def retrieve(directory, **options):
    """Retrieve observations within the default test window."""

    provider = JsonlObservationProvider(directory)

    return provider.retrieve(
        ObservationQuery(
            start=START,
            end=END,
            **options,
        )
    )


def test_temporal_boundaries(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-14",
        [
            outdoor_record(
                "2026-12-14T23:59:59",
                temperature_F=60,
            ),
        ],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:00:00",
                temperature_F=61,
            ),
            outdoor_record(
                "2026-12-15T00:59:59",
                temperature_F=62,
            ),
            outdoor_record(
                "2026-12-15T01:00:00",
                temperature_F=63,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert [o.value for o in observations] == [61, 62]

    assert observations[0].observed_at == START

    assert all(
        START <= o.observed_at < END
        for o in observations
    )


def test_sensor_identification(tmp_path):

    unknown = outdoor_record(
        "2026-12-15T00:10:00",
        temperature_F=90,
    )

    unknown["id"] = 9999

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
            greenhouse_record(
                "2026-12-15T00:10:00",
                temperature_C=20,
            ),
            unknown,
        ],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 2

    assert {
        o.sensor_id for o in observations
    } == {"WS02", "WS04"}


def test_sensor_and_measurement_filtering(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
                humidity=80,
            ),
            greenhouse_record(
                "2026-12-15T00:10:00",
                temperature_C=20,
                humidity=75,
            ),
        ],
    )

    observations = retrieve(
        tmp_path,
        sensor_ids=frozenset({"WS04"}),
        measurement_ids=frozenset({"humidity"}),
    )

    assert len(observations) == 1

    observation = observations[0]

    assert observation.sensor_id == "WS04"
    assert observation.measurement_id == "humidity"
    assert observation.value == 75
    assert observation.unit == "%"


def test_measurement_normalization(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            greenhouse_record(
                "2026-12-15T00:10:00",
                temperature_C=20.5,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 1

    observation = observations[0]

    assert observation.measurement_id == "temperature"
    assert observation.value == pytest.approx(68.9)
    assert observation.unit == "F"


def test_redundant_observations(tmp_path):

    record = outdoor_record(
        "2026-12-15T00:10:00",
        temperature_F=65,
        humidity=80,
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [record, record, record],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 2

    assert {
        o.measurement_id for o in observations
    } == {"temperature", "humidity"}


def test_conflicting_duplicate_policy(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=66,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 1

    # The last valid record in archive order wins.

    assert observations[0].value == 66


def test_baseline_retrieval(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-14",
        [
            outdoor_record(
                "2026-12-14T23:50:00",
                temperature_F=60,
                humidity=81,
            ),
            outdoor_record(
                "2026-12-14T23:59:00",
                temperature_F=61,
            ),
        ],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=62,
                humidity=82,
            ),
        ],
    )

    observations = retrieve(
        tmp_path,
        include_baseline=True,
    )

    baselines = {
        o.measurement_id: o.value
        for o in observations
        if o.observed_at < START
    }

    assert baselines == {
        "temperature": 61,
        "humidity": 81,
    }

    assert len(observations) == 4

    without_baseline = retrieve(tmp_path)

    assert len(without_baseline) == 2

    assert all(
        o.observed_at >= START
        for o in without_baseline
    )


def test_missing_baseline(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
        ],
    )

    observations = retrieve(
        tmp_path,
        include_baseline=True,
    )

    # Missing baseline observations are not synthesized.

    assert len(observations) == 1
    assert observations[0].observed_at >= START


def test_chronological_ordering(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:30:00",
                temperature_F=63,
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=61,
            ),
            outdoor_record(
                "2026-12-15T00:20:00",
                temperature_F=62,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert [o.value for o in observations] == [
        61, 62, 63,
    ]


def test_cross_date_retrieval(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-14",
        [
            outdoor_record(
                "2026-12-14T23:59:00",
                temperature_F=60,
            ),
        ],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:01:00",
                temperature_F=61,
            ),
        ],
    )

    provider = JsonlObservationProvider(tmp_path)

    observations = provider.retrieve(
        ObservationQuery(
            start=datetime(
                2026, 12, 14, 23, 0,
                tzinfo=timezone.utc,
            ),
            end=END,
        )
    )

    assert [o.value for o in observations] == [60, 61]


def test_timestamp_normalization(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
            outdoor_record(
                "2026-12-14T19:20:00-05:00",
                temperature_F=66,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 2

    assert all(
        o.observed_at.tzinfo == timezone.utc
        for o in observations
    )

    assert observations[0].observed_at.hour == 0
    assert observations[0].observed_at.minute == 10

    assert observations[1].observed_at.hour == 0
    assert observations[1].observed_at.minute == 20


def test_malformed_records(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            "{invalid json",
            [],
            None,
            outdoor_record(
                "invalid timestamp",
                temperature_F=99,
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=None,
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=[65],
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=float("nan"),
            ),
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
        ],
    )

    observations = retrieve(tmp_path)

    assert len(observations) == 1
    assert observations[0].value == 65


@pytest.mark.parametrize(
    "options",
    [
        {"sensor_ids": frozenset()},
        {"measurement_ids": frozenset()},
        {"sensor_ids": frozenset({"UNKNOWN"})},
        {"measurement_ids": frozenset({"unknown"})},
    ],
)
def test_empty_and_unknown_filters(tmp_path, options):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
        ],
    )

    assert retrieve(tmp_path, **options) == []


def test_empty_archive(tmp_path):

    assert retrieve(tmp_path) == []


def test_missing_archive(tmp_path):

    with pytest.raises(FileNotFoundError):

        retrieve(tmp_path / "missing")


def test_archive_preservation(tmp_path):

    path = write_archive(
        tmp_path,
        "2026-12-15",
        [
            outdoor_record(
                "2026-12-15T00:10:00",
                temperature_F=65,
            ),
        ],
    )

    original = path.read_bytes()

    retrieve(tmp_path)

    assert path.read_bytes() == original
