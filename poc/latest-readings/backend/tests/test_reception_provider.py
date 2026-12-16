"""
Picard Weather - Reception Event Provider Verification

Role
----
Verify retrieval and identification of sensor reception
events from synthetic raw acquisition records.

Verification Requirements
-------------------------
- Consolidate redundant messages into reception events.
- Preserve independent sensor transmission events.
- Anchor temporal grouping to the first received message.
- Preserve event timestamps and associated message counts.
- Enforce temporal query boundaries.
- Support grouping across query and archive date boundaries.
- Support sensor filtering.
- Exclude malformed and unregistered records.
- Reject invalid grouping configurations.
- Preserve original acquisition data.

Semantics
---------
Reception events represent observed sensor transmission
bursts rather than individual RF messages.

Messages within the configured grouping interval of the
first message are associated with the same event.

Grouping intervals are inclusive.

Query boundaries apply to consolidated event timestamps,
not individual raw message timestamps.

Constraints
-----------
All archive records and timestamps are synthetic.

Tests operate exclusively on temporary archive directories.

No production archive, RF hardware, acquisition service
or system clock dependency is permitted.

Scope Boundaries
----------------
These tests verify reception event identification and
retrieval, not reception reliability calculations or
environmental measurement normalization.

POC Limitations
---------------
Temporal grouping is an approximation of transmission
identity based on observed sensor behavior.

Protocol-specific sequence validation, distributed
receiver deduplication and concurrent archive access
are outside the verification scope.

Migration Considerations
------------------------
Transmission grouping tests should migrate with the
associated functionality into the formal ingestion
pipeline.

Storage-independent event retrieval requirements should
remain applicable to future reception providers.
"""

import json

from datetime import datetime, timedelta, timezone

import pytest

from reception_provider import (
    JsonlReceptionProvider,
    ReceptionQuery,
)


START = datetime(
    2026, 12, 15, 0, 0,
    tzinfo=timezone.utc,
)

END = START + timedelta(hours=1)


def make_record(offset_seconds, sensor_id="WS02"):
    """Construct a deterministic raw reception record."""

    identities = {
        "WS02": ("Acurite-5n1", 1534, "B"),
        "WS04": ("Acurite-Tower", 10392, "C"),
    }

    model, rf_id, channel = identities[sensor_id]

    timestamp = (
        START + timedelta(seconds=offset_seconds)
    )

    return {
        "time": timestamp.replace(
            tzinfo=None
        ).isoformat(),
        "model": model,
        "id": rf_id,
        "channel": channel,
        "battery_ok": 1,
        "mic": "CHECKSUM",
    }


def write_archive(directory, archive_date, records):
    """Write synthetic raw messages to a daily archive."""

    path = directory / f"{archive_date}.jsonl"

    with path.open("w", encoding="utf-8") as handle:

        for record in records:

            if isinstance(record, str):
                handle.write(record + "\n")
            else:
                handle.write(json.dumps(record) + "\n")

    return path


def retrieve(
    directory,
    *,
    grouping_seconds=2.0,
    **query_options,
):
    """Retrieve events using deterministic query defaults."""

    provider = JsonlReceptionProvider(
        directory,
        grouping_seconds=grouping_seconds,
    )

    fields = {
        "start": START,
        "end": END,
    }

    fields.update(query_options)

    return provider.retrieve(
        ReceptionQuery(**fields)
    )


@pytest.mark.parametrize(
    "offsets",
    [
        [60, 60, 60],
        [60, 60, 61],
        [60, 61, 62],
    ],
)
def test_redundant_message_grouping(tmp_path, offsets):

    write_archive(
        tmp_path,
        "2026-12-15",
        [make_record(offset) for offset in offsets],
    )

    events = retrieve(tmp_path)

    assert len(events) == 1
    assert events[0].sensor_id == "WS02"
    assert events[0].message_count == 3

    assert events[0].observed_at == (
        START + timedelta(seconds=60)
    )


def test_independent_transmissions(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60),
            make_record(61),
            make_record(79),
            make_record(79),
            make_record(98),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 3

    assert [
        event.message_count for event in events
    ] == [2, 2, 1]


def test_grouping_anchored_to_first_message(tmp_path):

    # Every consecutive message is two seconds apart.
    # Grouping by the previous message would incorrectly
    # consolidate the complete sequence into one event.

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60),
            make_record(62),
            make_record(64),
            make_record(66),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 2

    assert [
        event.message_count for event in events
    ] == [2, 2]

    assert events[1].observed_at == (
        START + timedelta(seconds=64)
    )


def test_configurable_grouping_threshold(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60),
            make_record(61),
            make_record(62),
        ],
    )

    events = retrieve(
        tmp_path,
        grouping_seconds=1.0,
    )

    assert len(events) == 2

    assert [
        event.message_count for event in events
    ] == [2, 1]


def test_sensor_isolation(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60, "WS02"),
            make_record(60, "WS04"),
            make_record(61, "WS02"),
            make_record(61, "WS04"),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 2

    assert {
        event.sensor_id for event in events
    } == {"WS02", "WS04"}

    assert all(
        event.message_count == 2
        for event in events
    )


def test_sensor_filtering(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60, "WS02"),
            make_record(60, "WS04"),
        ],
    )

    events = retrieve(
        tmp_path,
        sensor_ids=frozenset({"WS04"}),
    )

    assert len(events) == 1
    assert events[0].sensor_id == "WS04"


def test_chronological_ordering(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(98),
            make_record(60),
            make_record(79),
        ],
    )

    events = retrieve(tmp_path)

    assert [
        event.observed_at for event in events
    ] == [
        START + timedelta(seconds=60),
        START + timedelta(seconds=79),
        START + timedelta(seconds=98),
    ]


def test_temporal_boundaries(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-14",
        [make_record(-10)],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(0),
            make_record(3599),
            make_record(3600, "WS04"),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 2

    assert events[0].observed_at == START

    assert events[1].observed_at == (
        END - timedelta(seconds=1)
    )


def test_grouping_across_start_boundary(tmp_path):

    # The event began before the requested window.
    # Its redundant in-window message must not be
    # interpreted as a new reception event.

    write_archive(
        tmp_path,
        "2026-12-14",
        [make_record(-1)],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(0),
            make_record(19),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 1

    assert events[0].observed_at == (
        START + timedelta(seconds=19)
    )


def test_grouping_across_end_boundary(tmp_path):

    # An event beginning inside the window retains
    # its redundant messages received after the end.

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(3599),
            make_record(3600),
            make_record(3601),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 1
    assert events[0].message_count == 3

    assert events[0].observed_at == (
        END - timedelta(seconds=1)
    )


def test_grouping_across_archive_dates(tmp_path):

    write_archive(
        tmp_path,
        "2026-12-14",
        [make_record(-1)],
    )

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(0),
            make_record(1),
        ],
    )

    events = retrieve(
        tmp_path,
        start=START - timedelta(minutes=1),
    )

    assert len(events) == 1
    assert events[0].message_count == 3

    assert events[0].observed_at == (
        START - timedelta(seconds=1)
    )


def test_timestamp_normalization(tmp_path):

    record = make_record(60)

    record["time"] = "2026-12-14T19:01:00-05:00"

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            record,
            make_record(60),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 1
    assert events[0].message_count == 2
    assert events[0].observed_at.tzinfo == timezone.utc

    assert events[0].observed_at == (
        START + timedelta(seconds=60)
    )


def test_malformed_and_unregistered_records(tmp_path):

    unknown = make_record(60)
    unknown["id"] = 9999

    invalid_timestamp = make_record(60)
    invalid_timestamp["time"] = "invalid"

    missing_timestamp = make_record(60)
    del missing_timestamp["time"]

    write_archive(
        tmp_path,
        "2026-12-15",
        [
            "{invalid json",
            [],
            None,
            unknown,
            invalid_timestamp,
            missing_timestamp,
            make_record(60),
        ],
    )

    events = retrieve(tmp_path)

    assert len(events) == 1
    assert events[0].message_count == 1


@pytest.mark.parametrize(
    "sensor_ids",
    [
        frozenset(),
        frozenset({"UNKNOWN"}),
    ],
)
def test_empty_and_unknown_filters(tmp_path, sensor_ids):

    write_archive(
        tmp_path,
        "2026-12-15",
        [make_record(60)],
    )

    assert retrieve(
        tmp_path,
        sensor_ids=sensor_ids,
    ) == []


def test_empty_archive(tmp_path):

    assert retrieve(tmp_path) == []


def test_missing_archive(tmp_path):

    with pytest.raises(FileNotFoundError):

        retrieve(tmp_path / "missing")


@pytest.mark.parametrize(
    "grouping_seconds",
    [
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_grouping_configuration(
    tmp_path, grouping_seconds
):

    with pytest.raises(ValueError):

        JsonlReceptionProvider(
            tmp_path,
            grouping_seconds=grouping_seconds,
        )


@pytest.mark.parametrize(
    "end",
    [
        START,
        START - timedelta(seconds=1),
    ],
)
def test_invalid_query_range(end):

    with pytest.raises(ValueError):

        ReceptionQuery(
            start=START,
            end=end,
        )


@pytest.mark.parametrize(
    "start,end",
    [
        (START.replace(tzinfo=None), END),
        (START, END.replace(tzinfo=None)),
    ],
)
def test_timezone_naive_query_rejected(start, end):

    with pytest.raises(ValueError):

        ReceptionQuery(
            start=start,
            end=end,
        )


def test_query_timestamp_normalization():

    offset = timezone(timedelta(hours=-5))

    query = ReceptionQuery(
        start=START.astimezone(offset),
        end=END.astimezone(offset),
    )

    assert query.start == START
    assert query.end == END
    assert query.start.tzinfo == timezone.utc
    assert query.end.tzinfo == timezone.utc


def test_archive_preservation(tmp_path):

    path = write_archive(
        tmp_path,
        "2026-12-15",
        [
            make_record(60),
            make_record(61),
        ],
    )

    original = path.read_bytes()

    retrieve(tmp_path)

    assert path.read_bytes() == original
