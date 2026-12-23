# Picard Weather

A locally hosted weather information system for RF sensor acquisition,
historical data management, analytics and web-based visualization.

## Current Capabilities

The v0.4.0 proof of concept provides:

- Continuous RF reception and decoded message collection using rtl_433.
- Persistent, timestamped JSONL source records.
- Multiple weather sensor integration.
- Latest measurement retrieval through a versioned API.
- Backend historical analysis and periodic analytical snapshots.
- Observed extrema and experimental trend classification.
- RF reception reliability and diagnostics.
- 8 hour historical view of temperature and humidity.
- Responsive web presentation for desktop and mobile browsers.

### Historical Lookback POC

- Eight-hour temperature and relative humidity history.
- Backend aggregation into one-minute intervals.
- Multi-sensor scatter plots.
- Synchronized mouse, touch and keyboard cursor.
- Explicit missing-data representation.
- Independent historical snapshot retrieval.

See [Historical Weather Lookback](docs/historical-lookback.md)
for implementation details and verification results.

### Daily Rainfall POC

- Rainfall accumulation since local midnight.
- Sensor-specific previous-day baseline resolution.
- Eight-hour historical rainfall scatter plot.
- Shared temporal cursor across three historical plots.

See [Daily Rainfall Accumulation](docs/daily-rainfall.md).

## Technology

- Debian Linux
- RTL-SDR and rtl_433
- Python and FastAPI
- TypeScript and Vite
- pytest
- Git

## Architectural Direction

Picard Weather is intended to operate independently of external
cloud services for local acquisition, analytics and presentation.

Future development includes distributed RF acquisition, normalized
data ingestion, historical archives, interactive history views,
external forecasts, weather radar and notification integration.

See [Architectural Direction](docs/architecture.md) and
[Engineering Backlog](docs/backlog.md).

## Development

- Independent Git repository.
- Repository-local Python virtual environment.
- VS Code Remote SSH or equivalent development environment.
- Recorded message replay for development without RF hardware access.
- Explicit development and production separation.
- Independent verification before deployment.

See [Development](docs/development.md) for existing development guidance.

## Hardware

Validated RF receiver:

- Nooelec NESDR SMArt v5 USB SDR.

Validated sensor families:

- AcuRite Iris / 5-in-1.
- AcuRite Tower temperature and humidity sensors.

Distributed acquisition using a Dell Wyse 3040 is planned.

## Deployment Status

Continuous acquisition is operational as a native systemd service.

The v0.4.0 web POC remains an interim native deployment.
Independent versioned application artifacts, containerization,
automated deployment and rollback remain future engineering work.

The active web application release is v0.4.0,
deployed December 23, 2026.

Production executes from an independent, version-specific
release installation rather than the development repository.

Continuous RF acquisition remains independently operational.

## Project History

Picard Weather originated as a subproject of the Picard repository:

https://github.com/z3k3z/Picard

The standalone repository preserves the relevant historical commits,
development branches, integration merges and was split at the
v0.3.0 release tag.

## License

MIT. See [LICENSE](LICENSE).
