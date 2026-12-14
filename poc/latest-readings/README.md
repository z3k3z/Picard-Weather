# Picard Weather - Latest Readings POC

Application version: 0.2.0
API schema version: 1.0
Last validated: December 14, 2026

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
- Client-side rolling observation history.
- Measurement variability and trend classification.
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
- Native Node.js automated testing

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
- Cumulative rain counter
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

models.py
    Generic, versioned data contracts.

sensors.py
    Declarative sensor registry, RF identification criteria,
    measurement mappings and unit conversions.

readings.py
    Registry-driven retrieval of the latest observation
    for each configured measurement.

main.py
    FastAPI application, API endpoint and static frontend
    serving.

Adding another compatible sensor should require only a
sensor registry entry.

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

## Frontend Components

src/models.ts
    TypeScript data contracts.

src/api.ts
    API retrieval and schema compatibility checking.

src/main.ts
    Generic sensor and measurement rendering, refresh
    orchestration and trend integration.

src/formatters.ts
    Measurement labels, display units, numeric formatting
    and relative observation age.

src/history.ts
    Rolling, per-sensor and per-measurement observation
    history.

src/trends.ts
    Measurement-specific classification configuration
    and numerical trend classification.

src/trend-indicators.ts
    SVG representations of trend classifications.

src/style.css
    Presentation styling.

The frontend has no dependencies on specific sensor IDs.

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

Observation age updates during the existing refresh cycle.

## Observation History

History is maintained in browser memory.

- Maximum retention: 30 minutes.
- Maximum observations per measurement: 120.
- Duplicate observation timestamps are ignored.
- Out-of-order observations are ignored.
- Expired observations are removed.
- Non-numeric values are excluded.
- History is isolated by sensor and measurement ID.

Repeated retrieval of the same observation does not
constitute a new observation.

History is reset when the browser page is reloaded.

## Trend Classification

The following classifications are supported:

- Stable
- Plateauing upward
- Plateauing downward
- Transitioning upward
- Transitioning downward
- Variable
- Insufficient data
- Not applicable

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

## Development Execution

The persistent POC service uses port 8085.

To develop without disrupting that service, run the
development backend on port 8086.

From the backend directory:

    ~/Picard/weather/.venv/bin/python -m uvicorn main:app \
        --host 192.168.10.180 --port 8086 --reload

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

From the frontend directory:

    npx tsc --noEmit
    node --test tests/trends.test.ts

As of version 0.2.0, all 12 classifier tests passed.

Tests cover the six principal classifications,
insufficient observations, insufficient observation span,
stale data, unsupported measurements, unsupported units
and wind speed tolerance.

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

Validate and commit the intended release to trunk.

From the frontend directory:

    nvm use
    npx tsc --noEmit
    node --test tests/trends.test.ts
    npm run build -- --outDir dist-next

Verify the staged build before stopping the persistent
web service.

Stop development processes.

Stop the persistent web service:

    sudo systemctl stop weather-web-poc

Preserve the current dist directory under an available
backup name and rename dist-next to dist.

Start the persistent web service:

    sudo systemctl start weather-web-poc

Verify service health and desktop/Android access.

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
- Browser-local trend history.
- Potentially different classifications across clients.
- Browser background throttling may affect observation history.
- Observation ages and trend indicators remain unchanged
  during unsuccessful API refreshes.
- Limited trend description accessibility on touch devices.
- No formal production application architecture.

A previous frontend build alone is insufficient for a
complete application rollback.

## Disposition

Version 0.2.0 has been validated and deployed.

The POC is parked pending further observation and formal
application engineering.

Future development will follow the broader Picard platform
direction, including independently deployed, containerized
application features.
