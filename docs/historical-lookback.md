# Historical Weather Lookback

## Purpose

Provide a historical presentation of environmental
measurements using information retained in the raw
weather acquisition archive.

This implementation establishes a proof of concept
for historical retrieval, temporal aggregation and
interactive graphical presentation.

## Functional Scope

- Eight-hour historical lookback.
- One-minute temporal aggregation.
- Temperature and relative humidity.
- Multiple sensor series.
- Independent scatter plots sharing a temporal domain.
- Synchronized interactive temporal cursor.
- Explicit representation of missing observations.

## Architectural Responsibilities

### Acquisition

The acquisition service remains independent of
historical retrieval and presentation.

Raw decoded RF messages are retained without modification
by the historical subsystem.

### Historical Retrieval

The JSONL observation provider retrieves observations
associated with the requested sensors, measurement types
and temporal boundaries.

### Temporal Aggregation

Backend temporal aggregation reduces the resolution
of retrieved observations into fixed-duration intervals.

Aggregation is performed independently for each
sensor and measurement combination.

### API

The historical API exposes aggregated measurement
series through a versioned response contract.

### Presentation

The frontend renders historical snapshots without
reconstructing observations, interpolating missing
values or performing additional aggregation.

## Temporal Semantics

All historical series share a common temporal domain.

The historical window ends at the most recently
completed UTC minute.

Intervals use half-open boundaries:

    [interval_start, interval_end)

An eight-hour window at one-minute resolution contains
480 intervals per series.

The current incomplete minute is excluded.

Interval boundaries are derived from the common window
start, interval duration and zero-based interval index.

## Interval Data Model

Each interval has two properties:

- value: arithmetic mean of contributing observations.
- count: number of contributing observations.

A populated interval contains a finite numeric value
and a positive observation count.

An empty interval contains a null value and a zero count.

Example:

    {"value": 68.4, "count": 3}
    {"value": null, "count": 0}

Zero is a valid measurement and must not be interpreted
as missing information.

Contributing observation counts do not independently
establish reception reliability or temporal completeness.

## Aggregation Semantics

The backend computes an arithmetic mean of the
available observations within each interval.

The aggregation is sample-weighted, not time-weighted.

Missing observations are not interpolated.

Empty intervals retain their position within the
common temporal domain.

The resulting data represents observations received
by the acquisition system and does not imply continuous
sensor reception.

## Historical API

Endpoint:

    GET /api/weather/history

Optional query parameter:

    lookback_minutes

Default lookback: 480 minutes.

Supported lookback: 1 through 480 minutes.

Aggregation interval: 60 seconds.

Response schema version: 1.0.

The response contains:

- schema_version
- window_start
- window_end
- interval_seconds
- interval_count
- series

Each series contains:

- sensor_id
- sensor_name
- measurement_id
- unit
- intervals

All series must have identical interval cardinality.

Sensor and measurement combinations uniquely identify
individual series.

Historical responses are not cached by the browser.

## Frontend Retrieval Lifecycle

Historical retrieval operates independently of
periodic dashboard retrieval.

| Data source | Retrieval policy |
|---|---|
| Latest readings | 15-second refresh |
| Analytical snapshots | 60-second refresh |
| Historical readings | Once per page load |

The accepted historical snapshot remains fixed throughout
the page lifetime.

A full page reload initiates a new historical retrieval.

Cursor interaction does not initiate API requests.

Historical retrieval failures do not interrupt the
latest-readings or analytical polling workflows.

## Graphical Presentation

Historical information is appended to the existing
dashboard presentation.

Separate native SVG scatter plots present temperature
and relative humidity.

Both plots share identical horizontal geometry.

Sensor colors remain consistent across plots.

Temperature uses an observed-value-dependent vertical
domain.

Relative humidity uses a fixed 0–100 percent domain.

Each graphical point represents the mean value of
a populated interval and is positioned at its temporal
midpoint.

Missing intervals do not produce graphical points.

Connecting lines and interpolation are intentionally
excluded.

## Cursor Semantics

The cursor selects a temporal interval rather than
the nearest available graphical point.

Selection is synchronized across the plots.

The cursor reports:

- Selected interval boundaries.
- Sensor identity.
- Aggregated measurement value.
- Contributing observation count.

Unavailable measurements are explicitly identified.

Mouse, touch and keyboard interaction are supported.

Coordinate transformations account for responsive
SVG scaling.

Cursor selection does not modify the historical snapshot.

## Frontend Modules

| Module | Responsibility |
|---|---|
| history-models.ts | Historical response contract |
| history-api.ts | Retrieval and runtime validation |
| history-view.ts | Snapshot and presentation lifecycle |
| history-plot.ts | SVG scatter plot construction |
| history-geometry.ts | Temporal coordinate transformations |
| history-cursor.ts | Synchronized temporal selection |

No external charting library is required.

## Performance Characterization

A representative live-data benchmark was performed
on Picard on December 23, 2026.

| Metric | Result |
|---|---:|
| Lookback duration | 8 hours |
| Measurement series | 4 |
| Retrieved observations | 4,440 |
| Total interval slots | 1,920 |
| Populated intervals | 1,898 |
| Sample reduction | 57.25% |
| Observation retrieval | 151.227 ms |
| Temporal aggregation | 6.989 ms |
| Total processing | 158.215 ms |

Observed interval occupancy:

| Sensor | Populated intervals per series | Occupancy |
|---|---:|---:|
| WS02 | 478 / 480 | 99.58% |
| WS04 | 471 / 480 | 98.12% |

Interval occupancy is not equivalent to RF reception
reliability.

These results characterize a representative workload
and do not establish guaranteed performance or coverage.

## Verification

Verified December 23, 2026:

- 489 backend regression tests passed.
- Backend test execution: 2.19 seconds.
- 25 historical frontend regression tests passed.
- Successful TypeScript compilation.
- Successful production frontend build.
- Manual verification of scatter plot construction.
- Manual verification of synchronized cursor interaction.
- Manual verification of independent retrieval lifecycles.

Automated frontend tests cover historical response
validation and temporal coordinate transformations.

Browser-level rendering and interaction are verified
through manual acceptance testing.

## POC Limitations

- Fixed eight-hour frontend lookback.
- Fixed one-minute aggregation resolution.
- No independent historical navigation.
- No automatic historical refresh.
- Limited measurement types.
- Direct retrieval from the raw JSONL archive.
- Provisional graphical styling and vertical scaling.

## Formal Design Migration Considerations

Future engineering should consider:

- Sanitized ingestion into a working observation archive.
- Indexed temporal retrieval.
- Progressive resolution reduction as data ages.
- Dedicated historical archive schemas.
- User-selectable temporal boundaries and resolution.
- Additional measurement types and analytical overlays.
- Dedicated historical views and navigation.
- Historical data quality and reception characterization.
- Automated browser-level integration testing.

## v0.5.0 Rainfall Extension

December 23, 2026.

The historical POC now includes derived daily rainfall
accumulation in addition to temperature and humidity.

The current registered sensor inventory produces five
measurement series, each containing 480 intervals for
an eight-hour lookback.

Existing aggregation, interval contracts, plot geometry
and cursor coordination remain unchanged.

See [Daily Rainfall Accumulation](daily-rainfall.md).