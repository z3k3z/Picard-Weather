# Picard Weather - Latest Readings POC

Validated December 13, 2026.

## Objective

Demonstrate browser-based presentation of actual weather
station measurements served by Picard, including the
individual observation timestamp of each measurement.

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
- No application framework

Development:
- VS Code Remote SSH
- Python virtual environment
- Node.js 24 via NVM
- npm

## Data Source

Read-only access to the production raw JSONL archive:

    /var/lib/weather/raw/

The production acquisition service operates independently.

## Development Execution

Backend, from the backend directory:

    ~/Picard/weather/.venv/bin/python -m uvicorn main:app \
        --host 192.168.10.180 --port 8085 --reload

Frontend, from the frontend directory:

    nvm use
    npm ci
    npm run dev

Development URL:

    http://picard:5173

## Frontend Build

From the frontend directory:

    npm run build

FastAPI serves the compiled frontend from frontend/dist.

Consolidated application:

    http://picard:8085

API:

    http://picard:8085/api/weather/latest

API documentation:

    http://picard:8085/docs

## Validated Capabilities

- Live weather data retrieval.
- Individual measurement timestamps.
- Typed backend and frontend data contracts.
- Automatic frontend refresh.
- Desktop and Android browser access.
- Hostname-based access.
- Compiled frontend serving without Node.js or Vite running.
- Uninterrupted production RF acquisition.

## Known Limitations

- Hardcoded sensor identity.
- Hardcoded host address and development ports.
- Direct raw archive access.
- Inefficient whole-file reading.
- No optimized persistence schema.
- No runtime frontend response validation.
- No stale measurement indicators.
- No authentication or authorization.
- No formal application architecture.
- No production deployment configuration.

## Disposition

This implementation is an experimental baseline, not the
formal Weather application architecture.

Future implementation will follow collaborative design and
engineering standards similar to those established during
the Font Catalog Project.

The broader Picard platform will support independently
deployed, containerized application features.
