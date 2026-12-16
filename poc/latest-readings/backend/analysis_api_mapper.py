"""
Picard Weather - Analytical API Mapping

Role
----
Translate internal analytical snapshots and operational
state into public API response contracts.

Responsibilities
----------------
- Map internal analytical results to public representations.
- Group analytical results by sensor identity.
- Resolve sensor names using the sensor registry.
- Preserve analytical reporting windows and context.
- Map analytical snapshot metadata.
- Map periodic analytical service operational state.
- Exclude internal exception descriptions.

Scope Boundaries
----------------
This module does not retrieve observations, execute
analytical operations, access the cache directly,
schedule refreshes or implement HTTP endpoints.

Requirements
------------
- Preserve all analytical results within a snapshot.
- Preserve analytical value types and availability statuses.
- Preserve multiple reporting windows for the same operation.
- Resolve registered sensor names consistently with the
  latest-readings API.
- Support operational responses before initial publication.
- Avoid modifying internal analytical contracts.
- Produce responses independently of HTTP infrastructure.

Semantics
---------
Mapping represents an existing analytical snapshot
without performing additional analytical computation.

Sensor grouping does not change analytical result identity.

Reporting window duration is derived from the analytical
window boundaries.

Unavailable analytical values remain null and retain
their associated status.

Operational responses describe supplied service state
and, when available, the latest successful snapshot.

An absent snapshot produces null snapshot metadata.

Constraints
-----------
Internal analytical results must satisfy the public
API response model requirements.

Sensor identities must resolve through the sensor registry.

Mapping must not perform archive or network access.

Design Decisions
----------------
Explicit field mapping is used rather than automatic
serialization of internal dataclasses.

Sensor names are resolved from the existing sensor registry
to avoid maintaining a separate inventory.

Unknown sensor identities are treated as configuration
inconsistencies rather than silently omitted.

Sensor groups follow registry order.

Analytical results retain their original relative order
within each sensor group.

Internal exception descriptions are deliberately excluded.

POC Limitations
---------------
Mapping is performed independently for each API request.

Serialized response caching is not implemented.

Operational state and snapshot metadata may originate
from independently sampled internal state.

Sensor metadata reflects the current registry rather
than historical metadata associated with the snapshot.

Migration Considerations
------------------------
Formal mapping may incorporate versioned sensor metadata,
analytical provenance, data quality, resolution and
coverage information.

Public API evolution should remain independent of
internal analytical and persistence implementations.

Operational mapping may eventually migrate to a common
Picard system health API.
"""

from collections import defaultdict

from analysis_api_models import (
    AnalyticalResult,
    SensorAnalyses,
    AnalysisResponse,
    AnalysisStatusResponse,
)

from analysis_cache import AnalysisSnapshot
from analysis_models import AnalysisResult
from analysis_service import AnalysisServiceState
from sensors import SENSOR_REGISTRY


def map_analytical_result(
    result: AnalysisResult,
) -> AnalyticalResult:
    """Translate one internal analytical result."""

    return AnalyticalResult(
        measurement_id=result.measurement_id,
        analysis_id=result.analysis_id,
        value=result.value,
        unit=result.unit,
        status=result.status.value,
        window_seconds=(
            result.window_end - result.window_start
        ).total_seconds(),
        window_start=result.window_start,
        window_end=result.window_end,
        calculated_at=result.calculated_at,
        observation_count=result.observation_count,
        first_observed_at=result.first_observed_at,
        last_observed_at=result.last_observed_at,
        result_observed_at=result.result_observed_at,
    )


def map_analysis_snapshot(
    snapshot: AnalysisSnapshot,
) -> AnalysisResponse:
    """
    Translate a complete analytical snapshot into
    a sensor-oriented public response.
    """

    grouped: dict[str, list[AnalyticalResult]] = (
        defaultdict(list)
    )

    registered_ids = {
        sensor.sensor_id
        for sensor in SENSOR_REGISTRY
    }

    for result in snapshot.results:

        if result.sensor_id not in registered_ids:

            raise ValueError(
                "Unknown analytical sensor: "
                f"{result.sensor_id}"
            )

        grouped[result.sensor_id].append(
            map_analytical_result(result)
        )

    sensors = [
        SensorAnalyses(
            sensor_id=sensor.sensor_id,
            sensor_name=sensor.sensor_name,
            analyses=grouped[sensor.sensor_id],
        )
        for sensor in SENSOR_REGISTRY
        if sensor.sensor_id in grouped
    ]

    return AnalysisResponse(
        generation=snapshot.generation,
        evaluation_time=snapshot.evaluation_time,
        generated_at=snapshot.generated_at,
        sensors=sensors,
    )


def map_analysis_status(
    state: AnalysisServiceState,
    snapshot: AnalysisSnapshot | None,
) -> AnalysisStatusResponse:
    """
    Translate operational service state and available
    snapshot metadata into a public response.

    Internal exception descriptions are not exposed.
    """

    return AnalysisStatusResponse(
        running=state.running,
        refresh_in_progress=state.refresh_in_progress,
        refresh_interval_seconds=(
            state.refresh_interval_seconds
        ),
        attempt_count=state.attempt_count,
        success_count=state.success_count,
        failure_count=state.failure_count,
        consecutive_failures=state.consecutive_failures,
        last_attempt_at=state.last_attempt_at,
        last_success_at=state.last_success_at,
        last_failure_at=state.last_failure_at,
        current_generation=(
            snapshot.generation
            if snapshot is not None
            else None
        ),
        current_evaluation_time=(
            snapshot.evaluation_time
            if snapshot is not None
            else None
        ),
        current_generated_at=(
            snapshot.generated_at
            if snapshot is not None
            else None
        ),
        last_execution_duration_seconds=(
            snapshot.execution_duration_seconds
            if snapshot is not None
            else None
        ),
    )
