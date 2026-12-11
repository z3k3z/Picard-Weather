# Raw Weather Data Acquisition

## Purpose

Continuously collect unmodified decoded RF messages
independently of downstream processing, storage schema
and web presentation decisions.

## Design

- Python standard library implementation.
- rtl_433 provides RF reception and decoding.
- Every decoded message is retained.
- No deduplication, aggregation or normalization.
- UTC timestamps and daily JSONL files.
- Append-only storage with per-message flushing.
- No automatic data deletion.
- Independent acquisition and consumer lifecycles.

## Production Deployment

Interim native deployment established December 11, 2026.

- Service: weather-acquisition.service
- Service account: weather
- Hardware access group: plugdev
- Application: /opt/weather/acquisition/collector.py
- Persistent data: /var/lib/weather/raw/
- Logging: systemd journal
- Automatic startup: enabled
- Automatic restart on failure: configured

## Deployment

    ./scripts/deploy-acquisition.sh

## Operations

Check status:

    sudo systemctl status weather-acquisition

Stop acquisition for live RF development:

    sudo systemctl stop weather-acquisition

Resume acquisition:

    sudo systemctl start weather-acquisition

Monitor logs:

    sudo journalctl -fu weather-acquisition

Inspect archive size:

    sudo du -sh /var/lib/weather/raw

Count collected records:

    sudo sh -c 'wc -l /var/lib/weather/raw/*.jsonl'

## Data Archive

Daily files are named using UTC dates:

    YYYY-MM-DD.jsonl

Consumption does not imply deletion. Raw observations
remain available for analysis, replay and rebuilding
future optimized databases.

Estimated annual storage for one AcuRite Iris:
approximately 1.8 GB.

## Baseline Resource Consumption

Observed during initial production validation:

- Memory: 11.7 MiB
- Peak memory: 12.2 MiB
- Average CPU: approximately 0.86% of one logical CPU

## Future Containerization

The native systemd deployment is intentionally temporary.
The collector contains no systemd-specific application
logic or hardcoded production paths.

Future migration:

1. Build the acquisition container.
2. Stop and disable the native acquisition service.
3. Mount the existing raw archive into the container.
4. Grant restricted SDR hardware access.
5. Validate containerized acquisition.
6. Remove the obsolete native deployment.

Native deployment removal:

    ./scripts/remove-acquisition.sh

Removal preserves historical weather data.

## Deferred Requirements

- Automated exclusive RF ownership management.
- Read-only development access to production raw data.
- Consumer checkpoints and replay.
- Automated midnight rollover testing.
- Crash-durable disk synchronization.
- Long-term reception analysis.
- Automatic failure recovery validation.
- Startup following host reboot validation.
- Raw RF sample recording.
- Storage monitoring and retention policy.
