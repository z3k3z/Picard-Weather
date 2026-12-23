# Picard Weather - Engineering Backlog

Last updated: December 23, 2026.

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
| M05-POC | Latest readings web application | v0.3.0 deployed |
| M05-POC | Latest readings web application | v0.4.0 deployed |
| M05 | Formal web application engineering | Pending |
| M06 | Containerization and deployment | Pending |
| M07 | Additional sensor integration | Partially complete |
| M08 | Historical data and analytics | Backend analytics operational; historical lookback POC verified; formal archive engineering pending |
| M08-POC | Historical lookback and interactive presentation | v0.4.0 deployed; observation period |
| M09 | Operational hardening | Pending |

## RF Reception Reliability

Status: Observation period.

- Characterize WS04 transmission reception over extended periods.
- Observe operational expected versus received transmission burst metrics (10 min and 24h); extend characterization over longer periods.
- Evaluate observation gap distributions.
- Characterize RSSI, SNR and background noise.
- Compare reception performance under varying conditions.
- Establish per-sensor availability and freshness metrics.

## Distributed RF Acquisition

Status: Hardware ordered; implementation pending.

Selected hardware: Dell Wyse 3040, Intel Atom x5-Z8350,
2 GB RAM, 16 GB internal flash and integrated Wi-Fi.

A dedicated Linux acquisition node replaces the earlier
USB-over-IP bridge approach as the selected direction.

| ID | Work item |
|---|---|
| RF01 | Hardware inspection and Debian installation |
| RF02 | Wi-Fi, SSH and unattended power recovery |
| RF03 | External USB acquisition storage |
| RF04 | SDR and rtl_433 validation |
| RF05 | Reception characterization and placement |
| RF06 | Persistent acquisition buffer design |
| RF07 | Acquisition retrieval API |
| RF08 | Central ingestion and delivery acknowledgment |
| RF09 | Interruption recovery and duplicate handling |
| RF10 | Migration from Picard-local RF acquisition |

Acquisition must remain independent of central server
availability and temporary network interruptions.

Earlier rtl_tcp and USB-over-IP alternatives are superseded
for this implementation, but may be reconsidered if warranted.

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

## Backend Analytics POC

Status: v0.3.0 deployed December 16, 2026; observation period.

A01–A04 and A05b–A09 completed: historical retrieval, analytical contracts,
scalar extrema, trend classification, reception analysis, deterministic tests,
performance characterization, periodic cached execution and API publication.
A10.1–A10.9 completed: frontend contracts, retrieval, indexing, independent
polling, trends, sensor cards, extrema and reception diagnostics. A11 browser
analytics removal achieved by controlled merge. A12 consolidation, regression
and deployment acceptance completed; release documentation and tagging completed.
427 backend tests passed. A10.12 integrated acceptance limited to deployment.

- Empirically tune provisional backend trend parameters.
- Characterize long-term reception, gap distributions, RSSI/SNR and noise.
- Circular wind direction analytics remain deferred.
- A05 cumulative rainfall counter analysis deferred; experimental module is
  not operational. Future design must address resets, rollover, gaps, baseline
  uncertainty, rate and rolling/day totals. Raw counter remains latest-only.
- Consolidate benchmark configuration with the analytical orchestrator.
- Improve trend descriptions for touch devices.

Browser-local trend history, cross-session browser history persistence for
classification, and browser numerical classifier tests are superseded by
backend historical analysis. Classification is experimental and not an
authoritative event trigger.

## Frontend Freshness and Presentation

Status: A10.10 deferred by explicit decision; accepted POC limitations.

- Known defect: observation age can freeze during complete API outages.
- Independent one-second age presentation timer; no network requests or full
  card redraws from timer.
- Environmental and battery observation freshness, analytical snapshot age,
  separate API communication age/status, retained-data indication and recovery.
- Preserve measurement values and backend analytical statuses independently of
  presentation freshness. Use observation timestamps, snapshot evaluation time,
  and last successful communication time for their respective roles.
- Provisional proposals (not approved requirements): observation/battery current
  through 90 s, aging through 5 min, stale thereafter; analytics current through
  150 s, aging through 5 min, stale thereafter. Missing/invalid/future timestamps
  require explicit handling. Centralize policy and verify outage recovery.
- Measurement change animations for temperature, humidity and rainfall; compare
  rendered values, avoid initial/unchanged/age-only triggers, respect reduced motion.
- Historical scatter plots, synchronized temporal cursor, reading inspection,
  touch support and explicit missing-interval semantics validated by the
  historical lookback POC.
- Dedicated sensor history views, selectable lookback duration, selectable
  aggregation resolution and history navigation remain deferred.
  Exclude diagnostic control interactions from history navigation.
- Targeted DOM updates, keyboard focus preservation, tooltip and battery
  animation continuity.
- Historical API contract and temporal coordinate transformation tests
  established: 25 automated frontend tests passed.
- Comprehensive automated frontend regression and browser integration
  testing remain deferred.
- Review poller callback error isolation and nested response validation.

## Historical Lookback POC

Status: Development acceptance complete December 23, 2026.

H00-H08 completed: temporal aggregation, interval contracts,
historical API, independent frontend retrieval, scatter plots,
synchronized cursor interaction, regression tests and
engineering documentation.

H09: Merge and deployment pending.

Verified:

- 489 backend regression tests.
- 25 historical frontend regression tests.
- TypeScript compilation and production build.
- Manual rendering and interaction acceptance.

Deferred enhancements:

- Selectable temporal boundaries and aggregation resolution.
- Dedicated historical views and navigation.
- Additional historical measurement types.
- Historical analytical overlays.
- Expanded data coverage and quality characterization.
- Automated browser-level acceptance tests.

See [Historical Weather Lookback](historical-lookback.md).

## Historical Data Engineering

Status: Deferred formal design.

- Independent ingestion/sanitization/normalization pipeline and working archive.
- Separate historical archive; schema may differ from working archive.
- Age-dependent resolution reduction preserving provenance, coverage, observed
  extrema, counter accumulation/time uncertainty and reception statistics.
- Extend the validated historical series API to optimized working and
  historical archives; characterize query performance and maintain
  UTC temporal semantics.
- Distinguish sensor availability, RF reception and acquisition downtime.
- Define retention, recovery, data quality and migration requirements before
  committing to storage technology.

## Daily Rainfall POC

Status: Development acceptance complete December 23, 2026.

R00-R08 completed. R09 deployment pending.

Daily rainfall accumulation, previous-day baseline
resolution, generic caching, historical aggregation
and interactive presentation are verified.

561 backend and 30 frontend regression tests passed.

Remaining work:

- Counter reset and rollover empirical characterization.
- Rainfall rates and arbitrary-period accumulation.
- Reception-gap attribution uncertainty.
- Late-arriving observation and baseline correction handling.

See [Daily Rainfall Accumulation](daily-rainfall.md).
See [Generic Read-Through Value Cache](value-cache.md).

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


## External Weather Information

Status: Deferred.

| ID | Work item |
|---|---|
| WX01 | External weather provider evaluation |
| WX02 | NWS forecast acquisition and caching POC |
| WX03 | Forecast contracts and provenance |
| WX04 | Hourly and multi-day forecast presentation |
| WX05 | External weather station integration |
| WX06 | Interactive radar display POC |
| WX07 | Animated and historical radar |
| WX08 | NWS weather alert integration |
| WX09 | Forecast-driven notification rules |
| WX10 | Historical forecast accuracy analysis |

Potential providers include the National Weather Service,
Open-Meteo and Iowa Environmental Mesonet.

External observations and model predictions must remain
distinguishable from locally measured sensor observations.

Provider selection, data contracts and presentation design
remain pending.

