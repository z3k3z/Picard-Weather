"""
Picard Weather - Internal Analytical Contracts

Role
----
Define common, storage-independent contracts for
environmental measurement analysis.

Responsibilities
----------------
- Represent analytical requests.
- Represent analytical results.
- Preserve the temporal scope of analytical operations.
- Convey supporting observation information.
- Communicate result availability and validity.

Scope Boundaries
----------------
This module does not retrieve observations, perform
analytical calculations, persist analytical results,
define public API schemas or render results.

Requirements
------------
Analytical contracts shall support multiple sensors,
measurement types and analytical operations.

Adding an analytical operation should not require a
structural change to the common result contract.

Results shall retain sufficient temporal and supporting
observation information to support interpretation.

Semantics
---------
Analysis windows are start-inclusive and end-exclusive,
consistent with the observation retrieval contract.

An analytical result is derived information and shall
not be represented as an original sensor observation.

The calculation timestamp identifies when analysis was
performed, not when the underlying measurements occurred.

Observation count represents unique in-window observations
used by the analytical operation.

Preceding baseline observations are excluded from this count.

First and last observation timestamps describe the temporal
extent of the contributing in-window observations.

The result observation timestamp is populated only when
the analytical value corresponds to a specific observation,
such as a minimum or maximum.

A null result value represents an unavailable analytical
value, not a numerical zero.

A valid result does not necessarily imply complete
observation coverage throughout the analysis window.

Constraints
-----------
Analysis window timestamps must be timezone-aware.

The window start must precede the window end.

Analytical operation identifiers and measurement semantics
must be interpreted consistently by producers and consumers.

Design Decisions
----------------
Internal analytical contracts use immutable dataclasses.

Analytical operation identifiers are represented as strings
to allow new operations without structural model changes.

Result status is represented independently of result value.

Explicit window boundaries are retained rather than only
a window duration, supporting rolling and calendar-based
analytical periods.

POC Limitations
---------------
Result status is limited to a small set of provisional
validity and availability classifications.

Formal coverage metrics, quality flags, algorithm
versioning and detailed provenance are deferred.

Result construction does not yet enforce all temporal
and semantic invariants.

Migration Considerations
------------------------
Formal implementation should distinguish analytical
results derived from individual normalized observations
from results derived from aggregated historical data.

Observation counts alone may not adequately describe
data coverage or effective resolution.

Future contracts may require source resolution, coverage,
algorithm identity, algorithm version, quality indicators
and aggregation provenance.

Analytical contracts should remain independent of working
archive and historical archive persistence schemas.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from observations import MeasurementValue


class AnalysisStatus(StrEnum):
    """Availability and validity of an analytical result."""

    VALID = "valid"
    INSUFFICIENT_DATA = "insufficient_data"
    STALE_DATA = "stale_data"
    NOT_APPLICABLE = "not_applicable"
    INVALID_DATA = "invalid_data"


@dataclass(frozen=True, slots=True)
class AnalysisQuery:
    """Identify an analytical operation and its time window."""

    sensor_id: str
    measurement_id: str
    analysis_id: str
    start: datetime
    end: datetime

    def __post_init__(self) -> None:

        if (
            self.start.utcoffset() is None
            or self.end.utcoffset() is None
        ):
            raise ValueError(
                "Analysis timestamps must be timezone-aware"
            )

        if self.start >= self.end:
            raise ValueError(
                "Analysis start must precede analysis end"
            )


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """Represent a calculated analytical result and its context."""

    sensor_id: str
    measurement_id: str
    analysis_id: str

    value: MeasurementValue | None
    unit: str

    window_start: datetime
    window_end: datetime
    calculated_at: datetime

    observation_count: int

    status: AnalysisStatus

    first_observed_at: datetime | None = None
    last_observed_at: datetime | None = None
    result_observed_at: datetime | None = None
