"""
Picard Weather - JSONL Observation Provider

Role
----
Implement the storage-independent observation retrieval
contract using the existing raw JSONL acquisition archive.

Responsibilities
----------------
- Identify applicable archive files.
- Decode archived JSON records.
- Identify registered sensors.
- Normalize measurements using the sensor registry.
- Apply temporal and identity filters.
- Eliminate redundant observations.
- Retrieve preceding baseline observations when requested.
- Return chronologically ordered observations.

Scope Boundaries
----------------
This module does not control RF acquisition, modify the
archive, perform analytical calculations, manage analytical
results or participate in presentation.

Requirements
------------
- Operate against the live acquisition archive without
  interrupting its writer.
- Preserve actual observation timestamps.
- Support all registered sensors and measurement types.
- Remain independent of specific analytical use cases.
- Satisfy the ObservationProvider retrieval contract.

Semantics
---------
Archive filenames represent UTC calendar dates.

Timezone-naive timestamps in the existing archive are
interpreted as UTC, consistent with acquisition configuration.

Observation identity consists of sensor identifier,
measurement identifier and observation timestamp.

Redundant observations with identical identities are
collapsed. If conflicting values share an identity, the
last valid record encountered in archive order is retained.

Query windows are start-inclusive and end-exclusive.

Baseline observations precede the query start and are
retrieved independently for each selected measurement.

Malformed JSON records and records containing invalid
timestamps or unsupported measurement values are skipped.

Filesystem access failures are propagated rather than
silently interpreted as an absence of observations.

Constraints
-----------
The archive is sequential JSONL storage without indexes.

The acquisition service may append records while retrieval
is in progress.

Retrieval is read-only and does not provide transactional
snapshot isolation.

The provider assumes that archive filenames correctly
represent the UTC dates of contained observations.

Design Decisions
----------------
Measurement normalization is delegated to the existing
sensor registry.

Records are processed sequentially, avoiding whole-file
loading into memory.

Archive files outside the requested date range are excluded,
except where preceding baseline retrieval is necessary.

Results are deduplicated and ordered before being returned.

POC Limitations
---------------
Each retrieval scans the applicable archive files.

No persistent indexes or normalized measurement cache
are maintained.

Baseline retrieval may require scanning older archive files
when measurements have not recently been received.

Malformed records and conflicting duplicate observations
are not yet counted or reported as diagnostic metrics.

Retrieval results are materialized in memory.

Migration Considerations
------------------------
An optimized persistence provider should eventually
replace this implementation without requiring changes
to analytical algorithms.

Formal engineering should address retrieval diagnostics,
data provenance, resource limits, indexing, concurrent
access semantics and incremental ingestion.
The formal implementation is expected to introduce a distinct
ingestion pipeline responsible for validating, sanitizing,
deduplicating and normalizing raw acquisition records.

The resulting observations will populate an optimized working
archive intended for operational retrieval and analysis.

The working archive may implement age-dependent data resolution
and retention policies.

A separate historical archive may employ a different persistence
schema optimized for long-term analysis and historical summaries.

Resolution reduction must preserve measurement-specific semantics,
including extrema, accumulated quantities, state transitions and
data coverage information.

The retrieval-time normalization implemented in this POC is a
temporary substitution for the future ingestion pipeline.

"""

import json
import math

from datetime import date, datetime, timezone
from pathlib import Path

from observations import Observation, ObservationQuery
from sensors import SENSOR_REGISTRY


class JsonlObservationProvider:
    """Retrieve normalized observations from the raw archive."""

    def __init__(self, archive_dir: Path):
        self.archive_dir = archive_dir

    def retrieve(
        self,
        query: ObservationQuery,
    ) -> list[Observation]:
        """
        Retrieve observations satisfying the supplied query.

        Results are chronological, deduplicated and normalized.

        When requested, one preceding baseline observation
        per selected sensor and measurement is also returned.
        """

        start = query.start.astimezone(timezone.utc)
        end = query.end.astimezone(timezone.utc)

        sensor_lookup = {
            (
                sensor.rf_model,
                sensor.rf_id,
                sensor.rf_channel,
            ): sensor
            for sensor in SENSOR_REGISTRY
            if (
                query.sensor_ids is None
                or sensor.sensor_id in query.sensor_ids
            )
        }

        selected_measurements = {
            (sensor.sensor_id, definition.measurement_id)
            for sensor in sensor_lookup.values()
            for definition in sensor.measurements
            if (
                query.measurement_ids is None
                or definition.measurement_id
                    in query.measurement_ids
            )
        }

        if not selected_measurements:
            return []

        observations: dict[
            tuple[str, str, datetime], Observation
        ] = {}

        baselines: dict[
            tuple[str, str], Observation
        ] = {}

        if not self.archive_dir.is_dir():
            raise FileNotFoundError(
                f"Archive directory unavailable: "
                f"{self.archive_dir}"
            )

        archive_files = []

        for path in self.archive_dir.glob("*.jsonl"):

            try:
                archive_date = date.fromisoformat(path.stem)
            except ValueError:
                continue

            if archive_date > end.date():
                continue

            if (
                archive_date < start.date()
                and not query.include_baseline
            ):
                continue

            archive_files.append((archive_date, path))

        archive_files.sort(reverse=True)

        for archive_date, path in archive_files:

            # Once all requested baselines have been found,
            # earlier archive dates cannot improve them.

            if (
                archive_date < start.date()
                and selected_measurements
                    <= baselines.keys()
            ):
                break

            with path.open("r", encoding="utf-8") as handle:

                for line in handle:

                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if not isinstance(record, dict):
                        continue

                    rf_identity = (
                        record.get("model"),
                        record.get("id"),
                        record.get("channel"),
                    )

                    try:
                        sensor = sensor_lookup.get(rf_identity)
                    except TypeError:
                        continue

                    if sensor is None:
                        continue

                    try:
                        observed_at = datetime.fromisoformat(
                            record["time"]
                        )
                    except (KeyError, ValueError, TypeError):
                        continue

                    if observed_at.tzinfo is None:
                        observed_at = observed_at.replace(
                            tzinfo=timezone.utc
                        )
                    else:
                        observed_at = observed_at.astimezone(
                            timezone.utc
                        )

                    if observed_at >= end:
                        continue

                    before_window = observed_at < start

                    if (
                        before_window
                        and not query.include_baseline
                    ):
                        continue

                    for definition in sensor.measurements:

                        key = (
                            sensor.sensor_id,
                            definition.measurement_id,
                        )

                        if key not in selected_measurements:
                            continue

                        value = record.get(
                            definition.source_field
                        )

                        if value is None:
                            continue

                        try:
                            if definition.converter is not None:
                                value = definition.converter(
                                    value
                                )
                        except (
                            ValueError,
                            TypeError,
                            OverflowError,
                        ):
                            continue

                        if not isinstance(
                            value, (bool, int, float, str)
                        ):
                            continue

                        if (
                            isinstance(value, float)
                            and not math.isfinite(value)
                        ):
                            continue

                        observation = Observation(
                            sensor_id=sensor.sensor_id,
                            measurement_id=(
                                definition.measurement_id
                            ),
                            value=value,
                            unit=definition.unit,
                            observed_at=observed_at,
                        )

                        if before_window:

                            previous = baselines.get(key)

                            if (
                                previous is None
                                or observed_at
                                    >= previous.observed_at
                            ):
                                baselines[key] = observation

                        else:

                            identity = (
                                sensor.sensor_id,
                                definition.measurement_id,
                                observed_at,
                            )

                            observations[identity] = observation

        result = [
            *baselines.values(),
            *observations.values(),
        ]

        return sorted(
            result,
            key=lambda observation: (
                observation.observed_at,
                observation.sensor_id,
                observation.measurement_id,
            ),
        )
