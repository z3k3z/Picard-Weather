# Daily Rainfall Accumulation

## Purpose

Provide a meaningful daily rainfall measurement derived
from the cumulative counter reported by a rainfall sensor.

The POC replaces presentation of the raw cumulative
counter with rainfall accumulation since local midnight.

## Measurement Identity

Source measurement:

    rain_counter

Derived measurement:

    rainfall_today

Unit: inches.

The original counter remains preserved in the acquisition
archive and normalized observation retrieval contract.

The sensor registry continues to describe physically
received measurements.

## Baseline Semantics

The baseline is the latest valid counter observation
received from the same sensor during the preceding
local calendar day.

Daily rainfall accumulation is calculated as:

    accumulation = observed_counter - baseline_counter

Calendar-day boundaries use America/New_York.

Observation timestamps and historical query boundaries
remain UTC.

Calendar days may contain 23, 24 or 25 hours depending
upon daylight saving transitions.

The beginning of a new calendar day selects a new
baseline.

The observation timestamp of a derived measurement
is inherited from its source observation.

## Availability

Accumulation is unavailable when:

- The required previous-day baseline is absent.
- No current-day counter observation is available.
- The counter observation is invalid.
- The counter value is below the applicable baseline.

A missing baseline does not imply zero rainfall.

Earlier calendar days are not substituted for a missing
previous-day baseline.

An unchanged valid counter equal to the baseline
represents zero rainfall.

Reception gaps do not invalidate otherwise recoverable
accumulation.

## Numerical Semantics

Decimal arithmetic is used for counter subtraction.

Derived numeric values are converted to the existing
environmental observation value representation.

The underlying observation structure is unchanged.

## Latest Readings API

Endpoint:

    GET /api/weather/latest

The public rainfall measurement identity is
rainfall_today rather than rain_counter.

The existing measurement contract and schema version
1.0 are retained.

Baseline retrieval uses the generic ValueCache utility
to avoid repeated archive scans.

## Baseline Cache

Baseline identity consists of:

- Sensor identity.
- Previous local calendar date.

The rainfall service instance owns a fixed observation
provider and local time zone.

A change in calendar date selects a different cache key.

Unavailable baselines are not retained.

Explicit invalidation is supported through
LatestDailyRainfall.clear_baselines().

See value-cache.md for the generic cache contract.

Previously resolved baselines are assumed immutable.
Late-arriving historical observations may require future
invalidation or source revision handling.

## Historical Rainfall

Endpoint:

    GET /api/weather/history

The existing historical response includes an additional
rainfall_today measurement series for each registered
rainfall-capable sensor.

Derived rainfall observations are produced before
temporal aggregation.

All historical measurements continue to use arithmetic
mean aggregation.

Each rainfall interval represents the mean accumulated
rainfall observed during that interval, not the amount
of rain that fell during the interval.

The existing interval value and count model is retained.

Missing intervals remain unpopulated.

Historical windows spanning local midnight use the
applicable baseline for each calendar day.

Historical retrieval occurs on demand without retaining
a historical aggregate cache.

## Presentation

The dashboard presents Rainfall Today with two decimal
places and an observation age.

A third scatter plot presents the eight-hour rainfall
accumulation history.

The plot uses the existing common temporal geometry
and synchronized cursor.

The rainfall vertical scale begins at zero and is
dynamically scaled according to observed accumulation.

The cursor reports the interval mean and contributing
sample count.

No frontend rainfall calculations are performed.

## Live Characterization

December 23, 2026.

### Daily baseline observation

| Metric | Result |
|---|---:|
| Previous-day baseline | 12.81 in |
| Baseline proximity to midnight | 3 seconds |
| Reception gap across midnight | 37 seconds |
| Latest counter | 13.92 in |
| Derived daily rainfall | 1.11 in |
| Valid counter observations | 3,597 |
| Negative counter transitions | 0 |

### Historical aggregation benchmark

| Metric | Result |
|---|---:|
| Lookback | 8 hours |
| Interval resolution | 60 seconds |
| Derived observations | 762 |
| Interval slots | 480 |
| Populated intervals | 479 |
| Interval occupancy | 99.79% |
| Sample reduction | 37.14% |
| Retrieval and derivation | 227.872 ms |
| Aggregation | 1.451 ms |
| Total execution | 229.323 ms |

These results characterize representative observations
and do not establish guaranteed performance or reception
coverage.

## Verification

Development acceptance completed December 23, 2026.

- 561 backend regression tests passed in 2.28 seconds.
- 30 frontend regression tests passed.
- 46 daily rainfall tests passed.
- 15 generic cache tests passed.
- TypeScript compilation passed.
- Production frontend build passed.
- Live latest-readings and historical APIs verified.
- Historical scatter plot and synchronized cursor verified.

## Accepted POC Limitations

Counter continuity is assumed.

Battery replacement and counter rollover behavior have
not yet been empirically characterized.

A negative difference is rejected, but counter continuity
is not otherwise proven. An undetected counter reset can
produce incorrect accumulation.

The last observation preceding midnight may not precisely
represent the counter at midnight.

Rainfall occurring across a reception gap cannot be
attributed to exact times.

Historical interval means do not establish instantaneous
rainfall rate or exact interval accumulation.

Historical derivation and cached latest readings may
temporarily differ if the preceding day's archive is
subsequently modified.

## Deferred Engineering

- Counter reset and rollover characterization.
- Explicit counter continuity metadata.
- Arbitrary-period rainfall accumulation.
- Rainfall rate and intensity.
- Temporal attribution uncertainty.
- Optimized baseline persistence and retrieval.
- Late-arriving observation handling.
- Derived measurement provenance.