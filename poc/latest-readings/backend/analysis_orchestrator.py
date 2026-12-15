"""
Picard Weather - Analysis Orchestrator

Role
----
Coordinate execution of the configured environmental
and sensor reception analytical workload.

Responsibilities
----------------
- Determine applicable analytical targets.
- Establish consistent analytical window boundaries.
- Determine historical retrieval requirements.
- Retrieve supporting environmental observations.
- Retrieve supporting reception events.
- Reuse retrieved data across analytical operations.
- Execute configured analytical algorithms.
- Return a complete collection of analytical results.

Scope Boundaries
----------------
This module does not implement analytical algorithms,
storage-specific retrieval, periodic scheduling,
result caching, HTTP endpoints or presentation.

Requirements
------------
- Execute independently of the underlying storage
  implementation.
- Use the common analytical workload configuration.
- Establish a common evaluation time for all operations.
- Minimize repeated historical data retrieval.
- Produce results for all configured analytical targets,
  including targets with insufficient observations.
- Preserve algorithm-specific validity and availability
  statuses.
- Propagate unexpected execution failures to the caller.

Semantics
---------
An analytical execution evaluates the complete configured
workload relative to a common evaluation timestamp.

Individual analytical windows may differ in duration
but share the same end timestamp.

Analytical windows are start-inclusive and end-exclusive.

Unavailable analytical values remain represented in the
result collection with their associated status.

A completed execution does not imply that every analytical
result contains a valid value.

Expected data insufficiency is communicated by analytical
results. Unexpected execution failures prevent the
orchestrator from returning a completed result collection.

Constraints
-----------
Evaluation timestamps must be timezone-aware.

Providers must satisfy their documented retrieval contracts.

Analytical applicability is determined by the configured
sensor and measurement metadata.

Execution is synchronous and may perform blocking
filesystem access.

Design Decisions
----------------
Observation and reception providers are supplied through
dependency injection.

Each execution performs one environmental observation
retrieval and one reception event retrieval.

Retrieved collections are reused across all applicable
analytical operations.

Analytical targets are derived from configuration rather
than inferred from the presence of received observations.

Execution does not modify or retain previously calculated
results.

POC Limitations
---------------
All analytical operations execute sequentially.

Environmental and reception retrieval require separate
archive scans.

No incremental processing, parallel execution or
per-operation refresh schedules are implemented.

No partial result publication occurs following an
unexpected execution failure.

Cumulative counter analytics remain outside POC scope.

Migration Considerations
------------------------
Formal orchestration may support independently scheduled
analytical workloads, incremental processing and
configurable analytical policies.

Optimized working archive providers should be substitutable
without modification to analytical algorithms.

Future orchestration may incorporate resolution fallback,
data quality requirements and analytical dependencies.

The orchestration interface should remain independent
of public API schemas and presentation requirements.
"""

from datetime import datetime, timedelta, timezone

from analysis_config import (
    SCALAR_WINDOW_SECONDS,
    SCALAR_OPERATIONS,
    SENSOR_CADENCES,
    RECEPTION_WINDOW_SECONDS,
    RECEPTION_OPERATIONS,
    get_scalar_targets,
    get_trend_targets,
    get_reception_targets,
    get_environmental_measurement_ids,
    get_maximum_window_seconds,
)

from analysis_models import AnalysisQuery, AnalysisResult

from observations import (
    ObservationProvider,
    ObservationQuery,
)

from reception_provider import (
    ReceptionProvider,
    ReceptionQuery,
)

from scalar_analysis import analyze_scalar

from trend_analysis import (
    analyze_trend,
    TREND_CONFIGURATIONS,
)

from reception_analysis import analyze_reception


class AnalysisOrchestrator:
    """Execute the configured analytical workload."""

    def __init__(
        self,
        observation_provider: ObservationProvider,
        reception_provider: ReceptionProvider,
    ):

        self.observation_provider = observation_provider
        self.reception_provider = reception_provider

    def execute(
        self,
        evaluation_time: datetime | None = None,
    ) -> tuple[AnalysisResult, ...]:
        """
        Execute the complete configured analytical workload.

        All analysis windows share a common end timestamp.

        Unavailable analytical results are retained.
        Unexpected exceptions propagate to the caller.
        """

        if evaluation_time is None:
            evaluation_time = datetime.now(timezone.utc)

        if evaluation_time.utcoffset() is None:
            raise ValueError(
                "Evaluation timestamp must be timezone-aware"
            )

        end = evaluation_time.astimezone(timezone.utc)

        retrieval_start = end - timedelta(
            seconds=get_maximum_window_seconds()
        )

        scalar_targets = get_scalar_targets()
        trend_targets = get_trend_targets()
        reception_targets = get_reception_targets()

        environmental_sensor_ids = frozenset(
            target.sensor_id
            for target in (
                *scalar_targets,
                *trend_targets,
            )
        )

        # Retrieve environmental observations once and
        # reuse them across scalar and trend operations.

        observations = self.observation_provider.retrieve(
            ObservationQuery(
                start=retrieval_start,
                end=end,
                sensor_ids=environmental_sensor_ids,
                measurement_ids=(
                    get_environmental_measurement_ids()
                ),
            )
        )

        # Reception statistics require transmission events
        # rather than normalized environmental observations.

        events = self.reception_provider.retrieve(
            ReceptionQuery(
                start=end - timedelta(
                    seconds=max(RECEPTION_WINDOW_SECONDS)
                ),
                end=end,
                sensor_ids=frozenset(reception_targets),
            )
        )

        results: list[AnalysisResult] = []

        # Scalar extrema.

        for target in scalar_targets:

            for operation in SCALAR_OPERATIONS:

                query = AnalysisQuery(
                    sensor_id=target.sensor_id,
                    measurement_id=target.measurement_id,
                    analysis_id=operation,
                    start=end - timedelta(
                        seconds=SCALAR_WINDOW_SECONDS
                    ),
                    end=end,
                )

                results.append(
                    analyze_scalar(
                        query,
                        observations,
                    )
                )

        # Measurement-specific trend classification.

        for target in trend_targets:

            config = TREND_CONFIGURATIONS[
                (target.measurement_id, target.unit)
            ]

            query = AnalysisQuery(
                sensor_id=target.sensor_id,
                measurement_id=target.measurement_id,
                analysis_id="trend",
                start=end - timedelta(
                    seconds=config.window_seconds
                ),
                end=end,
            )

            results.append(
                analyze_trend(
                    query,
                    observations,
                )
            )

        # Sensor reception statistics.

        for window_seconds in RECEPTION_WINDOW_SECONDS:

            for sensor_id in reception_targets:

                cadence = SENSOR_CADENCES[sensor_id]

                for operation in RECEPTION_OPERATIONS:

                    query = AnalysisQuery(
                        sensor_id=sensor_id,
                        measurement_id="reception",
                        analysis_id=operation,
                        start=end - timedelta(
                            seconds=window_seconds
                        ),
                        end=end,
                    )

                    results.append(
                        analyze_reception(
                            query,
                            events,
                            expected_interval_seconds=cadence,
                        )
                    )

        # Return an immutable collection suitable for
        # subsequent publication as an analytical snapshot.

        return tuple(results)
