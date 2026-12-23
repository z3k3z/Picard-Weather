# Picard Weather - Architectural Direction

Established: December 19, 2026.

Status: Architectural direction; not a finalized design specification.

## Objectives

Provide independent local weather acquisition, historical data
management, analytics and presentation, with optional external
weather information and notification services.

## Architectural Principles

- Independent component development and deployment.
- Separation of acquisition, ingestion, storage, analytics and presentation.
- Persistent data ownership independent of executable code.
- Explicit data provenance, timestamps, units and validity semantics.
- Failure isolation and graceful degradation.
- Resource-efficient infrastructure.
- Reproducible development and production environments.
- Restricted and exclusive RF hardware ownership.
- Containerization where appropriate.

## Validated Interim Architecture

The v0.3.0 POC separates:

- Continuous RF acquisition and raw decoded message retention.
- Historical observation and reception retrieval.
- Analytical computation.
- Periodic analytical snapshot publication and caching.
- Versioned API contracts.
- Browser presentation.

Backend analytics use a common evaluation boundary and retain the
previous successful snapshot if a subsequent evaluation fails.

The browser consumes analytical results rather than calculating
measurement trends from locally accumulated observations.

Native systemd services, JSONL retrieval and single-process
analytical caching are interim implementation choices.

### Historical Lookback POC

Historical measurement retrieval and temporal aggregation
are backend responsibilities.

The historical API exposes aggregated measurement series
through a versioned data contract with common temporal
boundaries.

The presentation layer consumes these series without
performing additional aggregation or reconstructing
missing observations.

The current implementation retrieves observations
directly from the raw JSONL archive. This is an interim
implementation and does not establish the storage
architecture for the formal working or historical archives.

See [Historical Weather Lookback](historical-lookback.md).

Independent ingestion, sanitized working storage,
age-dependent resolution reduction and historical archive
design remain part of the formal architectural direction.

## Distributed Acquisition

A dedicated Linux acquisition node will decouple RF reception
from the physical location of the central application server.

Selected hardware for initial implementation: Dell Wyse 3040
with 2 GB RAM, 16 GB internal flash and integrated Wi-Fi.

The node will be responsible for:

- SDR hardware access.
- RF message decoding.
- Persistent decoded message buffering.
- Provision of an acquisition retrieval interface.
- Acquisition and storage health reporting.

Internal flash will primarily contain the operating system,
application code and configuration.

A separate USB storage device will contain acquisition data
and associated delivery state.

Acquisition must continue during temporary network interruptions.

Acquisition must not silently fall back to internal storage when
the designated external storage is unavailable.

Buffer retention, transfer acknowledgments, duplicate handling,
recovery semantics and API contracts require formal design.

## Central Ingestion and Storage

The central application server will consume observations
from acquisition nodes.

The ingestion flow will sanitize and normalize source records
without altering the original source archive.

Storage responsibilities will distinguish:

- Raw source observations.
- Normalized working data.
- Long-term historical archives.

Historical resolution may decrease with age, subject to preservation
of provenance, coverage, observed extrema, cumulative counter
semantics, temporal uncertainty and reception statistics.

Storage technology and schemas remain undecided.

## External Weather Information

Optional external providers may supply:

- Hourly and multi-day forecasts.
- Official weather station observations.
- Weather radar and associated geospatial products.
- Official weather watches, warnings and advisories.

External information must remain distinguishable from locally
measured observations.

Forecast issuance time, validity time, retrieval time and
provider provenance must be preserved.

External provider unavailability must not prevent local
acquisition, analytics or presentation.

## Notifications

Weather is a prospective consumer of shared notification
delivery and configurable event rules.

Analytical validity, observation freshness and communication
health are separate concepts.

Notification rules must use explicit validity and freshness
semantics rather than infer conditions from browser indicators.

No notification provider or rules engine has been selected.

## Platform Integration

Picard Weather is intended to integrate with a broader
application platform providing:

- Central web entry point.
- Declarative feature and endpoint registration.
- Shared authentication and authorization.
- Shared navigation.
- Notification delivery and event rules.
- Operational availability monitoring.
- Independent feature deployment.

Weather-specific implementation must not require unrelated
platform features to remain operational.

## Deployment

Production deployment should eventually use independent,
versioned and reproducible artifacts.

The deployed application must not depend upon an active
development working tree.

Automated deployment, rollback, dependency isolation and
container networking require further engineering.

The existing native services remain valid interim implementations.
