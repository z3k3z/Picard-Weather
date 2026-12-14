# Picard Weather - Engineering Backlog

Last updated: December 14, 2026.

## Milestone Status

| ID | Milestone | Status |
|---|---|---|
| M00 | Development environment | Complete |
| M01 | Sensor inventory | Established; ongoing |
| M02 | RF receiver validation | Complete |
| M03A | Continuous acquisition | Operational |
| M03B | Exclusive RF ownership management | Deferred |
| M03C | Capture and replay | Pending |
| M04A | Data characterization | In progress |
| M04B | Measurement consumer and persistence | Pending |
| M05-POC | Latest readings web application | v0.2.0 deployed |
| M05 | Formal web application engineering | Pending |
| M06 | Containerization and deployment | Pending |
| M07 | Additional sensor integration | Partially complete |
| M08 | Historical data and analytics | Deferred |
| M09 | Operational hardening | Pending |

## RF Reception Reliability

Status: Observation period.

- Characterize WS04 transmission reception over extended periods.
- Measure expected versus received transmission bursts.
- Evaluate observation gap distributions.
- Characterize RSSI, SNR and background noise.
- Compare reception performance under varying conditions.
- Establish per-sensor availability and freshness metrics.

## Remote RF Receiver Deployment

Status: Deferred.

Objective:
Decouple the physical location of the SDR receiver and antenna
from Picard to optimize RF reception.

Requirements:

- Commercially available appliance.
- Avoid custom hardware builds.
- Wi-Fi connectivity.
- Ethernet and PoE desirable.
- Compatibility with existing RTL-SDR receiver.
- Compatibility with Debian and rtl_433.
- Automatic recovery following network or power interruptions.
- No cloud dependency or recurring subscription.
- Target purchase price: $50-75.

Candidate technologies:

- Native rtl_tcp appliance: preferred architecture.
- VirtualHere CloudHub: promising alternative.
- USB-over-IP bridge: compatibility verification required.
- SMLIGHT SLZB-U2L: SDR compatibility unverified.
- Silex DS-700AC: cost prohibitive.

No suitable turnkey product has been confirmed.

## Additional Environmental Measurements

Status: Deferred.

Candidates include:

- Barometric pressure.
- Solar irradiance.
- UV index.
- Water temperature.
- Soil moisture and temperature.
- Leaf wetness.
- Lightning detection.
- Particulate matter.
- Greenhouse CO2 concentration.

Barometric pressure is a leading candidate for completing
basic meteorological coverage.

Additional sensor purchases require frequency, decoder
and hardware compatibility verification.

## Measurement Trend Classification

Status: Observation period.

- Empirical tuning of provisional classification parameters.
- Observation history persistence across browser sessions.
- Independent observation age refresh timer.
- Trend invalidation during API outages.
- Android-friendly classification descriptions.
- Circular wind direction analysis.
- Rainfall rate and variability analysis.
- Automated observation-history tests.
- Continuous backend trend analysis, if warranted.

Frontend trend classifications are experimental presentation
aids and are not authoritative operational event triggers.

## Formal Application Engineering

Status: Pending.

- Formal sensor registry architecture.
- External configuration management.
- Normalized measurement semantics and unit conventions.
- Optimized measurement consumer and persistence schema.
- Historical measurements API.
- Data freshness and availability management.
- Comprehensive automated tests.
- Authentication and authorization.
- Dependency management.
- Independent development and production environments.
- Versioned deployment artifacts.
- Automated deployment and rollback.
- Containerized deployment.
- Integration with the Picard application gateway.

## Platform Dependencies

The Weather application is a prospective consumer of:

- Shared Picard notification delivery.
- Configurable event rules.
- External availability monitoring.
- Unified application gateway.
- Declarative feature and endpoint registration.

These are platform-level workstreams rather than
Weather-specific implementations.
