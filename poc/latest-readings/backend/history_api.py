"""
Picard Weather - Historical Observation API

Role
----
Expose on-demand historical measurement aggregation
through a versioned HTTP API.

Responsibilities
----------------
- Establish historical retrieval boundaries.
- Select supported numeric measurement series.
- Retrieve normalized observations.
- Invoke temporal aggregation.
- Map aggregate results to public API contracts.
- Derive supported calendar-day rainfall observations.

Semantics
---------
The historical window ends at the most recently completed
UTC clock-minute boundary at request evaluation time.

The requested lookback consists of complete one-minute
intervals.

Temperature and relative humidity series are derived
from the registered sensor inventory.

Missing intervals remain explicitly represented.

Historical retrieval executes only in response to a request.
No periodic computation or historical cache is maintained.

Rainfall accumulation series are established for sensors
providing normalized cumulative rainfall counters.

Daily rainfall observations are derived using the applicable
previous-calendar-day baseline before temporal aggregation.

All historical series use arithmetic mean aggregation.

Historical rainfall interval values represent mean daily
accumulation, not rainfall occurring during the interval.

Constraints
-----------
The POC supports lookback durations from 1 to 480 minutes.

Blocking archive retrieval executes outside the HTTP
asynchronous event loop.

Archive access is read-only.

Archive access failures are distinguished from valid
historical windows containing no observations.

Migration Considerations
------------------------
Future implementations may support explicit historical
boundaries, alternative resolutions, additional measurement
types and optimized persistence providers.
"""

import logging

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from observations import ObservationProvider, ObservationQuery
from sensors import SENSOR_REGISTRY

from temporal_aggregation import (
    AggregationWindow,
    SeriesDefinition,
    aggregate_observations,
)

from history_api_models import (
    HistoricalInterval,
    HistoricalReadings,
    HistoricalSeries,
)

from daily_rainfall import (
    SOURCE_MEASUREMENT_ID,
    DERIVED_MEASUREMENT_ID,
    RAINFALL_UNIT,
    retrieve_daily_rainfall,
)

LOGGER = logging.getLogger(__name__)

DEFAULT_LOOKBACK_MINUTES = 480
MAX_LOOKBACK_MINUTES = 480
INTERVAL_SECONDS = 60

SUPPORTED_MEASUREMENTS = frozenset({
    "temperature",
    "humidity",
})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_history_router(
    provider: ObservationProvider,
    clock: Callable[[], datetime] = utc_now,
) -> APIRouter:
    """Construct the history router with injected dependencies."""

    router = APIRouter()

    @router.get(
        "/api/weather/history",
        response_model=HistoricalReadings,
        tags=["weather"],
    )
    def get_history(
        response: Response,
        lookback_minutes: Annotated[
            int,
            Query(
                ge=1,
                le=MAX_LOOKBACK_MINUTES,
            ),
        ] = DEFAULT_LOOKBACK_MINUTES,
    ) -> HistoricalReadings:

        evaluation_time = clock()

        if evaluation_time.utcoffset() is None:
            raise ValueError(
                "Evaluation clock must be timezone-aware"
            )

        end = evaluation_time.astimezone(
            timezone.utc
        ).replace(
            second=0,
            microsecond=0,
        )

        window = AggregationWindow(
            start=end - timedelta(
                minutes=lookback_minutes
            ),
            end=end,
            interval_seconds=INTERVAL_SECONDS,
        )

        definitions = tuple(
            SeriesDefinition(
                sensor_id=sensor.sensor_id,
                measurement_id=measurement.measurement_id,
                unit=measurement.unit,
            )
            for sensor in SENSOR_REGISTRY
            for measurement in sensor.measurements
            if measurement.measurement_id
                in SUPPORTED_MEASUREMENTS
        )

        rainfall_definitions = tuple(
            SeriesDefinition(
                sensor_id=sensor.sensor_id,
                measurement_id=DERIVED_MEASUREMENT_ID,
                unit=RAINFALL_UNIT,
            )
            for sensor in SENSOR_REGISTRY
            if any(
                measurement.measurement_id
                    == SOURCE_MEASUREMENT_ID
                for measurement in sensor.measurements
            )
        )

        sensor_names = {
            sensor.sensor_id: sensor.sensor_name
            for sensor in SENSOR_REGISTRY
        }

        query = ObservationQuery(
            start=window.start,
            end=window.end,
            sensor_ids=frozenset(
                definition.sensor_id
                for definition in definitions
            ),
            measurement_ids=SUPPORTED_MEASUREMENTS,
        )

        try:

            observations = provider.retrieve(query)

            if rainfall_definitions:

                rainfall_observations = retrieve_daily_rainfall(
                    provider,
                    window.start,
                    window.end,
                    sensor_ids=frozenset(
                        definition.sensor_id
                        for definition in rainfall_definitions
                    ),
                )

                observations = [
                    *observations,
                    *rainfall_observations,
                ]
        except OSError as error:
            LOGGER.exception(
                "Historical observation retrieval failed"
            )
            raise HTTPException(
                status_code=503,
                detail="Historical observations unavailable",
            ) from error

        aggregated = aggregate_observations(
            observations,
            definitions + rainfall_definitions,
            window,
        )

        response.headers["Cache-Control"] = "no-store"

        return HistoricalReadings(
            window_start=window.start,
            window_end=window.end,
            interval_seconds=window.interval_seconds,
            interval_count=window.bucket_count,
            series=[
                HistoricalSeries(
                    sensor_id=series.definition.sensor_id,
                    sensor_name=sensor_names[
                        series.definition.sensor_id
                    ],
                    measurement_id=(
                        series.definition.measurement_id
                    ),
                    unit=series.definition.unit,
                    intervals=[
                        HistoricalInterval(
                            value=bucket.mean,
                            count=bucket.sample_count,
                        )
                        for bucket in series.buckets
                    ],
                )
                for series in aggregated
            ],
        )

    return router
