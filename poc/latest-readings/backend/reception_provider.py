"""
Picard Weather - Reception Event Provider

Role
----
Provide normalized sensor reception events derived from
the raw RF acquisition archive.

Responsibilities
----------------
- Retrieve raw messages associated with registered sensors.
- Consolidate redundant messages into reception events.
- Preserve event timestamps and received message counts.
- Support time-based retrieval and sensor filtering.

Scope Boundaries
----------------
This module does not calculate reception reliability,
evaluate RF signal quality, normalize environmental
measurements or modify the acquisition archive.

Requirements
------------
- Identify sensors using the existing sensor registry.
- Distinguish transmission events from redundant messages.
- Return reception events in chronological order.
- Operate independently of environmental measurement
  retrieval.
- Preserve the original acquisition archive.

Semantics
---------
A reception event represents the successful reception
of at least one message from a sensor transmission burst.

Messages from the same sensor arriving within the
configured grouping interval of the first message are
considered part of the same transmission event.

The event timestamp is the timestamp of its first
received message.

Message count represents the number of raw received
messages associated with the event.

Query windows are start-inclusive and end-exclusive
and apply to reception event timestamps.

An absent reception event does not establish whether
the sensor failed to transmit or the acquisition system
failed to receive the transmission.

Constraints
-----------
Raw archive filenames represent UTC calendar dates.

Timezone-naive archive timestamps are interpreted as UTC.

The grouping threshold must be substantially shorter
than the nominal sensor transmission cadence.

The current acquisition archive uses second-resolution
timestamps.

Design Decisions
----------------
A two-second grouping threshold is used by default.

Characterization of WS02 and WS04 demonstrated redundant
message intervals of zero or one second, with clear
separation from successive transmission events.

Grouping is anchored to the first message of each event
rather than the most recent message. This avoids chaining
successive messages into an indefinitely extended event.

The retrieval window is extended by the grouping interval
at both boundaries to reduce event truncation and duplicate
counting at query boundaries.

POC Limitations
---------------
Temporal grouping is an approximation of transmission
event identity.

No protocol-specific sequence validation is performed.

Raw message timestamps are materialized and sorted
before event consolidation.

Acquisition downtime is not independently identified.

RF signal quality statistics are not retained in the
reception event contract.

Migration Considerations
------------------------
Transmission event identification should migrate to the
formal ingestion pipeline.

The working archive should preserve reception events
independently of normalized environmental measurements.

Historical aggregation should preserve reception counts,
expected transmission counts and reception gap statistics.

Distributed acquisition may require additional receiver
identity and cross-receiver deduplication semantics.
"""

import json
import math

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

from sensors import SENSOR_REGISTRY


@dataclass(frozen=True, slots=True)
class ReceptionEvent:
    """Represent one observed sensor transmission event."""

    sensor_id: str
    observed_at: datetime
    message_count: int


@dataclass(frozen=True, slots=True)
class ReceptionQuery:
    """Define reception event retrieval criteria."""

    start: datetime
    end: datetime
    sensor_ids: frozenset[str] | None = None

    def __post_init__(self) -> None:

        if (
            self.start.utcoffset() is None
            or self.end.utcoffset() is None
        ):
            raise ValueError(
                "Reception query timestamps must be timezone-aware"
            )

        start = self.start.astimezone(timezone.utc)
        end = self.end.astimezone(timezone.utc)

        if start >= end:
            raise ValueError(
                "Reception query start must precede end"
            )

        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)


class ReceptionProvider(Protocol):
    """Storage-independent reception retrieval interface."""

    def retrieve(
        self,
        query: ReceptionQuery,
    ) -> list[ReceptionEvent]:
        ...


class JsonlReceptionProvider:
    """Derive reception events from raw acquisition records."""

    def __init__(
        self,
        archive_dir: Path,
        grouping_seconds: float = 2.0,
    ):

        if (
            not math.isfinite(grouping_seconds)
            or grouping_seconds <= 0
        ):
            raise ValueError(
                "Grouping interval must be finite and positive"
            )

        self.archive_dir = archive_dir
        self.grouping_seconds = grouping_seconds

    def retrieve(
        self,
        query: ReceptionQuery,
    ) -> list[ReceptionEvent]:
        """
        Retrieve reception events within the query window.

        Raw message retrieval includes a small boundary
        margin to support transmission grouping.
        """

        sensor_lookup = {
            (
                sensor.rf_model,
                sensor.rf_id,
                sensor.rf_channel,
            ): sensor.sensor_id
            for sensor in SENSOR_REGISTRY
            if (
                query.sensor_ids is None
                or sensor.sensor_id in query.sensor_ids
            )
        }

        if not sensor_lookup:
            return []

        if not self.archive_dir.is_dir():
            raise FileNotFoundError(
                f"Archive directory unavailable: "
                f"{self.archive_dir}"
            )

        margin = timedelta(
            seconds=self.grouping_seconds
        )

        scan_start = query.start - margin
        scan_end = query.end + margin

        timestamps: dict[str, list[datetime]] = (
            defaultdict(list)
        )

        for path in sorted(
            self.archive_dir.glob("*.jsonl")
        ):

            try:
                archive_date = date.fromisoformat(
                    path.stem
                )
            except ValueError:
                continue

            if not (
                scan_start.date()
                <= archive_date
                <= scan_end.date()
            ):
                continue

            with path.open(
                "r", encoding="utf-8"
            ) as handle:

                for line in handle:

                    try:
                        record = json.loads(line)

                        identity = (
                            record.get("model"),
                            record.get("id"),
                            record.get("channel"),
                        )

                        sensor_id = sensor_lookup.get(
                            identity
                        )

                        if sensor_id is None:
                            continue

                        timestamp = datetime.fromisoformat(
                            record["time"]
                        )

                    except (
                        ValueError,
                        TypeError,
                        KeyError,
                        AttributeError,
                    ):
                        continue

                    if timestamp.tzinfo is None:
                        timestamp = timestamp.replace(
                            tzinfo=timezone.utc
                        )
                    else:
                        timestamp = timestamp.astimezone(
                            timezone.utc
                        )

                    if scan_start <= timestamp <= scan_end:

                        timestamps[sensor_id].append(
                            timestamp
                        )

        events: list[ReceptionEvent] = []

        for sensor_id, received in timestamps.items():

            received.sort()

            event_start = received[0]
            message_count = 1

            for timestamp in received[1:]:

                elapsed = (
                    timestamp - event_start
                ).total_seconds()

                if elapsed <= self.grouping_seconds:

                    message_count += 1

                else:

                    events.append(
                        ReceptionEvent(
                            sensor_id=sensor_id,
                            observed_at=event_start,
                            message_count=message_count,
                        )
                    )

                    event_start = timestamp
                    message_count = 1

            events.append(
                ReceptionEvent(
                    sensor_id=sensor_id,
                    observed_at=event_start,
                    message_count=message_count,
                )
            )

        return sorted(
            (
                event
                for event in events
                if query.start <= event.observed_at < query.end
            ),
            key=lambda event: (
                event.observed_at,
                event.sensor_id,
            ),
        )
