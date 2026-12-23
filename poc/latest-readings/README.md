# Picard Weather - Latest Readings POC

Application version: 0.3.0
API schema version: 1.0
Last validated: December 16, 2026

## Objective

Demonstrate browser-based presentation of actual environmental
sensor measurements served by Picard.

This implementation is an experimental baseline, not the
formal Weather application architecture.

## Validated Capabilities

- Concurrent monitoring of multiple environmental sensors.
- Registry-driven sensor identification and measurement mapping.
- Generic, versioned measurement data contracts.
- Individual measurement observation timestamps.
- Relative observation age presentation.
- Absolute observation timestamp tooltips.
- Backend historical observation retrieval and trend classification.
- Observed 24-hour minima and maxima.
- Reception reliability and detailed diagnostics over 10-minute and 24-hour windows.
- Periodically published, cached analytical snapshots.
- Sensor cards, battery status and independent diagnostic expansion preferences.
- Automatic frontend refresh.
- Desktop and Android browser access.
- Persistent web service independent of SSH sessions.
- Independent, uninterrupted RF acquisition.

## Technology Stack

Backend:
- Python
- FastAPI
- Pydantic
- Uvicorn

Frontend:
- TypeScript
- Vite
- HTML/CSS
- SVG trend indicators
- No application framework

Development:
- VS Code Remote SSH
- Python virtual environment
- Node.js 24 via NVM
- npm
- pytest backend regression tests and incremental Node/browser frontend verification

Deployment:
- Native systemd service
- Compiled static frontend served by FastAPI

## Architecture

The production RF acquisition service continuously writes
decoded sensor messages to:

    /var/lib/weather/raw/

The web application accesses this archive in read-only mode.

Acquisition, measurement retrieval, API delivery and browser
presentation remain separate responsibilities.

The web application does not control the RF receiver.

```text
RF acquisition -> UTC JSONL raw archive (append-only)
                     |                     |
                     v                     v
                Latest readings      Historical providers
                     |                     |
                     |              Analytical orchestrator
                     |                     |
                     |              Periodic service -> atomic cache
                     |                     |
                     v                     v
                Latest API           Analysis and status APIs
                     |                     |
                     +----------+----------+
                                v
                       Independent browser pollers
                                |
                       State, index, sensor cards
```

The analytics POC performs read-only retrieval from the raw archive.
It does not establish a normalized working archive or a separate historical
archive. Analysis is independent of browser activity. One process owns the
periodic service and its in-memory snapshot cache.

## Registered Sensors

### WS02 - Outdoor Weather Station

- Device: AcuRite Iris
- RF model: Acurite-5n1
- RF identifier: 1534
- Channel: B

Measurements:
- Temperature
- Relative humidity
- Wind speed
- Wind direction
- Daily rainfall
- Battery status

### WS04 - Greenhouse

- Device: AcuRite temperature/humidity sensor
- RF model: Acurite-Tower
- RF identifier: 10392
- Channel: C

Measurements:
- Temperature
- Relative humidity
- Battery status

## Backend Components

| Module | Responsibility |
|---|---|
| `models.py` | Generic latest-measurement contracts |
| `sensors.py` | Registry, RF identity, field mappings and conversions |
| `readings.py` | Latest observation retrieval |
| `observations.py`, `jsonl_provider.py` | Historical observation contracts and JSONL retrieval |
| `analysis_models.py` | Analytical queries, results and status contracts |
| `scalar_analysis.py`, `trend_analysis.py` | Observed extrema and trend classification |
| `reception_provider.py`, `reception_analysis.py` | Burst grouping and reception statistics |
| `analysis_config.py` | Configured targets, cadence and reporting windows |
| `analysis_orchestrator.py` | Execute configured analyses at a common evaluation boundary |
| `analysis_cache.py`, `analysis_service.py` | Immutable snapshots, atomic publication and periodic execution |
| `analysis_api_models.py`, `analysis_api_mapper.py`, `analysis_api.py` | Public contracts, mapping and HTTP delivery |
| `main.py` | FastAPI lifecycle, routes and static frontend |
| `counter_analysis.py` | Deferred experimental cumulative counter analysis; not executed operationally |
| `benchmark_analytics.py`, `benchmark_analysis_service.py`, `benchmark_analysis_api.py` | POC performance measurement utilities |

Historical queries use timezone-aware UTC half-open intervals `[start, end)`.
Raw filenames are UTC dates; timezone-naive raw timestamps are interpreted as
UTC. Malformed records and invalid values are skipped. Duplicate observations
for a sensor, measurement and timestamp resolve to the last valid value.
The provider supports optional baseline retrieval. Raw records are not modified.

Scalar extrema operate on finite numeric observations, exclude booleans,
reject mixed units, and resolve ties to the earliest observation. A single
valid observation is sufficient. Extrema are observed values, not guaranteed
physical extrema during gaps in reception.

The periodic service runs immediately at startup and waits 60 seconds after
completion before its next execution (configurable through
`WEATHER_ANALYSIS_REFRESH_SECONDS`). Execution does not overlap. All 39 results
share one evaluation boundary. Publication is atomic; failure retains the
previous successful snapshot. Generation numbers are process-local and reset
on restart. The status and snapshot interfaces are independently synchronized;
a brief mismatch between them is possible. Single-worker deployment is assumed.

Adding sensors requires registry configuration and review of analytical targets,
reception cadence and frontend presentation mappings; it is not yet fully
configuration-driven.

## API Contract

Endpoint:

    GET /api/weather/latest

Schema version: 1.0

The response contains:

- schema_version
- sensors[]
    - sensor_id
    - sensor_name
    - measurements[]
        - measurement_id
        - value
        - unit
        - observed_at

Measurement values may be numeric, boolean, string or null.

Unavailable observations are represented by null values
and null observation timestamps.

Observation timestamps are expressed in UTC.

Adding sensors or measurement types does not require a
schema version change.

Breaking structural changes require a new major schema
version.

Application and schema versions are independent.

### Analytical snapshot

`GET /api/weather/analysis` returns schema version 1.0, generation,
`evaluation_time`, `generated_at` and sensors with `sensor_id`, `sensor_name`
and `analyses[]`. Each result includes `measurement_id`, `analysis_id`, `value`,
`unit`, `status`, `window_seconds`, `window_start`, `window_end`, `calculated_at`,
`observation_count`, `first_observed_at`, `last_observed_at` and
`result_observed_at`. The last three timestamps are nullable. Values may be
null; status is independent of value. Statuses are `valid`, `insufficient_data`,
`stale_data`, `not_applicable` and `invalid_data`.

HTTP 503 indicates no snapshot has yet been published. A retained snapshot can
still be returned with HTTP 200 following an execution failure. Its evaluation
time is authoritative for snapshot age.

`GET /api/weather/analysis/status` returns schema version, running and refresh
state, refresh interval, attempt/success/failure/consecutive failure counters,
last attempt/success/failure timestamps, current generation/evaluation/generated
timestamps and last execution duration. Unavailable timestamps and generation
metadata can be null. Status is available even before the first snapshot.
Both analytical endpoints use `Cache-Control: no-store`.

| Analytical coverage | WS02 | WS04 | Total |
|---|---:|---:|---:|
| Observed 24-hour minimum and maximum | 6 | 4 | 10 |
| Trend classification | 3 | 2 | 5 |
| Reception statistics (six per window, two windows) | 12 | 12 | 24 |
| Total | 21 | 18 | 39 |

Temperature and humidity are analyzed for both sensors; wind speed for WS02.
Wind direction, battery status and daily rainfall remain latest-only.

## Frontend Components

| Module(s) under `src/` | Responsibility |
|---|---|
| `models.ts`, `analysis-models.ts` | Latest and analytical contracts |
| `api.ts`, `analysis-api.ts` | Independent API clients and schema checks |
| `analysis-index.ts` | Lookup by sensor, measurement, analysis and window |
| `poller.ts`, `app-state.ts` | Fixed-delay polling, timeouts and retained last-good state |
| `analysis-presentation.ts` | Explicit supported analytical targets and windows |
| `main.ts`, `sensor-card.ts` | Presentation orchestration and card construction |
| `formatters.ts`, `extrema-formatters.ts` | Display values, units, ages and extrema |
| `trend-indicators.ts`, `battery-indicator.ts` | SVG indicators and status presentation |
| `reception-formatters.ts`, `reception-summary.ts`, `reception-diagnostics.ts` | Reception values, reliability meters and expandable diagnostics |
| `presentation-state.ts` | Page-local diagnostic expansion preferences |
| `style.css` | Responsive presentation |

Latest readings poll every 15 seconds; analytics every 60 seconds. Requests
have a five-second timeout and do not overlap within each poller. Last accepted
data is retained on retrieval failure. Initial analytical unavailability is
explicitly represented. A lower generation after a server restart is accepted.
No browser numerical trend or historical analytics remain. The frontend contains
explicit sensor-specific analytical presentation mappings for the POC.

Cards display measurement values, units, observation ages, applicable 24-hour
extrema and trends; battery state is in the header. Low battery flashes red
(with reduced-motion accommodation); unavailable battery state uses a question
mark. Reception summaries show both windows and diagnostics expose five other
statistics per window. The meter is capped at 100% visually, but the numeric
reliability is not capped. Expansion preferences survive successful refreshes
and failures independently for each sensor, but reset on page reload.
The browser does not routinely poll the analytical status endpoint.

## Observation Age

The frontend calculates observation age using the browser
clock and the absolute UTC observation timestamp.

Examples:

- Just now
- 15s ago
- 2m 12s ago
- 3h 15m ago
- 1d 4h ago

The absolute observation timestamp remains available
through a desktop browser tooltip.

Invalid and future timestamps are handled explicitly.

Observation age updates during successful card reconstruction. During a complete
API outage, the displayed age can freeze; an independent age timer is deferred.

## Historical Retrieval and Reception Analytics

Browser-local observation history was removed in v0.3.0. Historical analysis
now uses the raw archive through backend providers. No public historical series
endpoint or interactive history chart is implemented.

Reception events group decoded messages for a sensor into bursts anchored to
the first message, using a two-second grouping threshold. Query margins support
grouping across reporting and UTC day boundaries. Nominal cadence is 18.75 s
for WS02 and 16 s for WS04. WS02 alternates payload types; individual temperature
or rain observations need not arrive at every transmission.

For each sensor and 600- and 86400-second reporting window:

- Expected transmission count = window duration / nominal cadence (fractional allowed).
- Received transmission count = grouped events, not decoded message count.
- Reception reliability = received / expected × 100%; may exceed 100%.
- Mean reception interval = mean of gaps between consecutive received events.
- Maximum reception gap = longest such gap; ties resolve to earliest, with the result timestamp at the terminating event.
- Expected transmission interval = configured nominal cadence.

Zero received events is valid if retrieval succeeded. Mean and maximum intervals
require at least two events and exclude leading/trailing gaps at window edges.
Reception statistics do not distinguish RF loss from acquisition downtime.
RSSI, SNR and long-term reception characterization remain deferred.

## Historical Lookback and Interactive Presentation

The historical lookback POC retrieves an eight-hour
historical snapshot containing one-minute aggregated
temperature and relative humidity measurements.

Endpoint:

    GET /api/weather/history?lookback_minutes=480

Historical data is retrieved once per page load and
remains independent of periodic latest-reading and
analytical snapshot retrieval.

Native SVG scatter plots share a common temporal
domain and synchronized interval-selection cursor.

Historical values are computed by the backend.

Missing observations are explicitly represented and
are not interpolated.

Development acceptance, December 23, 2026:

- 489 backend tests passed in 2.19 seconds.
- 25 historical frontend tests passed.
- TypeScript compilation and production build verified.
- Manual historical presentation acceptance completed.

See [Historical Weather Lookback](../../docs/historical-lookback.md)
for the complete technical specification, performance
characterization and engineering constraints.

## Trend Classification

The following classifications are supported:

- Stable
- Plateauing upward
- Plateauing downward
- Transitioning upward
- Transitioning downward
- Variable

The six classifications are values; insufficient data, stale data, invalid data
and not applicable are separate analytical statuses.

Classification evaluates:

- Overall measurement range.
- Net directional change.
- Directional consistency.
- Earlier versus recent rate of change.
- Observation count, span and freshness.

Directional consistency is calculated as absolute net
change divided by total absolute movement.

Plateauing indicates substantially diminishing directional
movement, not a prediction of future equilibrium.

### Provisional Classification Parameters

Parameter                 Temperature  Humidity  Wind speed
Analysis window           10 min       10 min    5 min
Stable range              0.5 F        2 pp      1 mph
Minimum observations      6            6         6
Minimum observation span  3 min        3 min     2 min
Maximum observation age   3 min        3 min     2 min
Directional consistency   70%          70%       70%
Plateau rate ratio        40%          40%       40%

Humidity tolerance is expressed in percentage points.

Wind speed tolerance is implemented internally as
1.609344 km/h.

These parameters are experimental and subject to empirical
refinement.

Wind direction, cumulative rainfall and battery status
are currently excluded from classification.

Trend indicators represent classifications rather than
actual historical plots.

## Daily Rainfall Accumulation
[Daily Rainfall Accumulation](../../docs/daily-rainfall.md)

[Generic Read-Through Value Cache](../../docs/value-cache.md)

## Development Execution

The persistent POC service uses port 8085.

To develop without disrupting that service, run the
development backend on port 8086.

From the backend directory:

    ~/Picard/weather/.venv/bin/python -m uvicorn main:app \
        --host 192.168.10.180 --port 8086

A compiled frontend/dist directory must exist because
the backend mounts that directory during initialization.

From the frontend directory:

    nvm use
    npm ci
    npm run dev

Vite configuration:

- Port: 5173
- Allowed hostname: picard
- API proxy target: port 8086

Development interface:

    http://picard:5173

Development API:

    http://picard:8086/api/weather/latest

## Automated Validation

From `backend/`:

```bash
~/Picard/weather/.venv/bin/python -m pytest tests -q
~/Picard/weather/.venv/bin/python -m pip check
```

From `frontend/`:

```bash
npx --no-install tsc --noEmit
```

Consolidated release validation on December 16: **427 backend tests passed in
2.20 seconds**, no warnings reported; dependency consistency and TypeScript
compilation passed. Tests cover retrieval, analytical contracts, algorithms,
configuration, orchestration, cache, periodic service, API mapping, routes and
application lifecycle. Incremental Node and browser checks covered frontend
formatting, indexing, polling, indicators, cards, responsiveness, all 24
reception results and recovery. Production browser acceptance passed.
The former `tests/trends.test.ts` was removed with browser trend calculation.
A persistent automated frontend suite remains deferred; `npm test` is not a
functional test entry point.

### Performance evidence

| Test | Observed result |
|---|---|
| Historical retrieval and 39 analyses, five iterations | Mean 238.41 ms; max 243.38 ms; peak RSS 19.32 MiB |
| Retrieval share | 90.8% of execution time; two archive scans |
| Periodic service, 600 s | 10/10 successful; mean 240.766 ms; peak RSS 21.38 MiB; 0.560% of one CPU core including monitoring |
| API mapping / serialization | 0.259 / 0.179 ms; snapshot ~15.95 kB |
| Loopback API sustained P95 latest / analysis / status | 10.966 / 5.987 / 4.656 ms |
| Production initial sample | 3/3 successful; latest execution 352.75 ms; systemd memory 40.1M (peak 41.7M) |
| Production frontend build | 103 ms; JS 21.40 kB (gzip 6.49); CSS 5.56 kB (gzip 1.54) |

Benchmarks reflect the POC dataset and hardware, not performance guarantees.
The API benchmark did not capture an active analytical refresh sample, so overlap
latency is not characterized conclusively. The original benchmark configuration
should eventually be reconciled with the orchestrator. Production timing is a
single initial sample, not evidence of a regression.

## Persistent Deployment

Service:

    weather-web-poc.service

Service definition:

    weather/config/weather-web-poc.service

The service executes from the existing development tree
using the weather Python virtual environment.

It runs independently of SSH and VS Code sessions.

The service is enabled for automatic startup and configured
to restart following process failure.

Persistent application:

    http://picard:8085

API:

    http://picard:8085/api/weather/latest

Swagger documentation:

    http://picard:8085/docs

### Deployment Procedure

Validate and commit the intended release to `POC_Latest_Readings`.
Record the source revision and back up the active compiled distribution and
service definition outside the repository before switching versions.

From the frontend directory:

    nvm use
    npx tsc --noEmit
    npm run build -- --outDir dist-next

Verify the staged build before stopping the persistent
web service.

Stop development processes.

Stop the persistent web service:

    sudo systemctl stop weather-web-poc

Preserve any existing dist-previous directory under a unique backup name.
Rename dist to dist-previous and dist-next to dist while the web service is
stopped. Verify the staged build and keep the previous source revision reachable.

Start the persistent web service:

    sudo systemctl start weather-web-poc

Verify service health, OpenAPI application version, all three API endpoints,
39 analytical results, advancing generations, static assets and browser access.
Verify that raw acquisition remains active.

### v0.3.0 deployment record

- Deployed December 16, 2026 at 12:00 EST; operational acceptance passed.
- Implementation merge: `eced23974b4705fe0fc025dccd20165cf81ae628`.
- Parents: `9093dbb` (v0.2.0 POC) and `d53ec5c` (Backend_Analytics).
- Controlled two-parent merge retained POC documentation and ignore exclusions,
  selected backend/frontend implementation from Backend_Analytics and removed
  obsolete browser analytics files. 56 changed files; 19,248 insertions and
  679 deletions. No service configuration change.
- Active distribution: `frontend/dist`; previous: `frontend/dist-previous`.
- External backup: `~/picard-deployment-backups/POC_v0.2.0/`, containing dist,
  source-commit.txt and weather-web-poc.service.txt.
- Local source rollback refs: `rollback/POC_v0.2.0` and
  `rollback/Backend_Analytics_premerge`.

### Rollback procedure (manual)

Stop the web service and any development servers. Preserve the failed release
source and distribution; ensure the working tree is clean. Check out the
previous source using `git switch --detach rollback/POC_v0.2.0` (does not
rewrite the consolidated branch). Restore the verified v0.2.0 distribution from
the external backup, preserving the current dist under a unique backup name.
Check dependency compatibility and restore the service definition only if it
has changed. Start the web service, verify OpenAPI version 0.2.0, latest API,
assets and browser operation. Leave acquisition running. To redeploy, return
to the accepted release revision and restore or rebuild its matching frontend.
This rollback procedure has not been executed end-to-end; source and frontend
backup equivalence were verified.

The production RF acquisition service does not require
a restart.

### Operational Commands

    systemctl status weather-web-poc
    systemctl is-enabled weather-web-poc
    sudo systemctl stop weather-web-poc
    sudo systemctl start weather-web-poc
    sudo systemctl restart weather-web-poc
    sudo journalctl -fu weather-web-poc

## Known Limitations

- Deployment directly from the development source tree.
- No isolated, versioned deployment artifacts.
- No automated rollback.
- Hardcoded development addresses and ports.
- Sensor registry maintained in Python source code.
- Direct raw archive access.
- Whole-file archive reading.
- Potential full archive scan for unavailable measurements.
- No optimized measurement persistence schema.
- No comprehensive runtime frontend response validation.
- No authentication or authorization.
- No historical API endpoint.
- Observation ages can freeze during complete API outages.
- Retained analytical information lacks explicit snapshot freshness styling.
- Battery observation freshness and independent age timer are deferred.
- Card reconstruction may interrupt keyboard focus, tooltips and animation phases.
- Browser background throttling may delay polling.
- Single-process in-memory cache; raw retrieval cost grows with archive workload.
- Limited trend description accessibility on touch devices.
- No formal production application architecture.

A previous frontend build alone is insufficient for a
complete application rollback.

## Dependency Baseline

Validated environment: Python 3.13.5, FastAPI 0.168.0, Pydantic 2.14.4,
Uvicorn 0.56.0, Starlette 1.10.0, pytest 9.2.0, HTTPX 0.29.0 and HTTPX2 2.18.1;
Node.js 24.24.0, npm 11.21.3, Vite 8.4.2. TypeScript declared as ^7.0.2 in
package.json; exact installed version not supplied. Use `npm ci` with the
existing lockfile. See `python-environment-v0.3.0.txt` for the observed shared
Python environment, not a minimal production requirements manifest.

## Disposition

Version 0.3.0 has been validated and deployed. The backend analytics POC is
parked pending further observation and formal engineering. Freshness and failure
presentation enhancements were explicitly deferred for this release, along with
rainfall analytics and comprehensive automated frontend testing. See the
engineering backlog for remaining work. Future development follows the broader
Picard platform direction, including independently deployed containerized features.


### v0.4.0 deployment record

Deployed December 23, 2026.

Functional enhancements:

- Historical temperature and relative humidity API.
- Eight-hour lookback with one-minute aggregation.
- Explicit interval value and sample count model.
- Multi-sensor SVG scatter plots.
- Synchronized interactive temporal cursor.
- Independent historical retrieval once per page load.

Verification:

- 489 backend regression tests passed.
- 25 historical frontend regression tests passed.
- TypeScript compilation and Vite production build passed.
- Independent release candidate acceptance passed.
- Production API and browser acceptance passed.

Operational changes:

- Production installation separated from development repository.
- Committed source exported using git archive.
- Compiled frontend artifacts transferred to release directory.
- Independent Python virtual environment established using
  the verified dependency manifest.
- Release source commit retained in source-commit.txt.
- Production service redirected through a systemd override.
- Previous v0.3.0 operational installation retained.

Release installation:

    ~/picard-weather-releases/v0.4.0/

Production service:

    weather-web-poc.service

Service override:

    90-release-v0.4.0.conf

Production port: 8085.

Release candidate acceptance port: 8087.

The continuous RF acquisition service and raw data archive
remain independent of web application deployment.

Rollback is achieved by removing the release-specific
systemd override, reloading systemd configuration and
restarting the web service.

See ../../docs/historical-lookback.md for detailed
historical subsystem documentation.

### v0.5.0 deployment record

Deployed December 23, 2026.

Enhancements:

- Daily rainfall accumulation since local midnight.
- Generic thread-safe read-through value cache.
- Sensor-specific daily rainfall baselines.
- Eight-hour historical rainfall scatter plot.
- Synchronized cursor across three historical plots.

Verification:

- 561 backend regression tests passed.
- 30 frontend regression tests passed.
- Independent release candidate acceptance passed.
- Production acceptance passed.

Operational installation:

    ~/picard-weather-releases/v0.5.0/

Service override:

    90-release-v0.5.0.conf

The v0.4.0 installation and corresponding service
override remain available for immediate rollback.

Continuous RF acquisition remained uninterrupted.