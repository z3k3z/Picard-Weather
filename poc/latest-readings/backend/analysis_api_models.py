"""
Picard Weather - Analytical API Response Contracts

Role
----
Define the public analytical and operational API
response schemas.

Responsibilities
----------------
- Define analytical result representations.
- Group analytical results by registered sensor.
- Represent analytical snapshot metadata.
- Represent analytical service operational state.
- Establish explicit API schema version identifiers.

Scope Boundaries
----------------
This module does not execute analytical operations,
retrieve observations, manage cached snapshots,
schedule refreshes or implement HTTP endpoints.

Requirements
------------
- Preserve analytical result identity and context.
- Support multiple reporting windows for an operation.
- Support numeric, textual and Boolean result values.
- Preserve unavailable analytical values and statuses.
- Expose snapshot generation and temporal metadata.
- Support generic sensor-oriented consumption.
- Expose operational information independently of
  analytical content.
- Exclude internal exception descriptions.

Semantics
---------
The analytical response represents one successfully
published analytical snapshot.

Individual analytical results may be unavailable.

A null analytical value does not represent zero.

Window duration is expressed in seconds.

Analytical windows are start-inclusive and end-exclusive.

Evaluation time represents the common analytical
window end.

Generation time represents completion of analytical
processing.

Snapshot generation identifiers are local to the
application process lifetime.

Operational state represents the service state when
the operational response is constructed.

A null current generation indicates that no analytical
snapshot has been successfully published.

Constraints
-----------
Temporal fields represent timezone-aware timestamps.

Analytical statuses use the documented API vocabulary.

Observation counts and operational counters are
nonnegative.

Public API schemas must remain independent of internal
cache and service implementation structures.

Design Decisions
----------------
Pydantic models define the public serialization and
validation contracts.

Analytical and operational responses are independently
versioned.

Analytical result identities include reporting windows.

Sensor-oriented grouping follows the established
latest-readings API convention.

Internal analytical statuses are represented by an
explicit public API vocabulary to avoid accidental
contract expansion.

Internal exception descriptions are deliberately
excluded from the operational response.

POC Limitations
---------------
No historical analytical snapshot retrieval is supported.

No client-selected analytical operation filtering
is supported.

No persistent snapshot generation identifiers are
provided.

Operational state and snapshot metadata may be sampled
independently during an active refresh.

No formal API compatibility negotiation is implemented.

Migration Considerations
------------------------
Formal API evolution should establish compatibility
requirements, schema migration policies and documented
deprecation procedures.

Future analytical contracts may include data quality,
coverage, resolution, provenance and algorithm version
metadata.

Operational response contracts may eventually migrate
to a common Picard system health API.
"""

from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
)


AnalyticalValue = bool | int | float | str | None


AnalyticalStatus = Literal[
    "valid",
    "insufficient_data",
    "stale_data",
    "not_applicable",
    "invalid_data",
]


class AnalyticalResult(BaseModel):
    """Public representation of an analytical result."""

    measurement_id: str
    analysis_id: str

    value: AnalyticalValue
    unit: str
    status: AnalyticalStatus

    window_seconds: float = Field(gt=0)

    window_start: AwareDatetime
    window_end: AwareDatetime

    calculated_at: AwareDatetime

    observation_count: int = Field(ge=0)

    first_observed_at: AwareDatetime | None = None
    last_observed_at: AwareDatetime | None = None
    result_observed_at: AwareDatetime | None = None


class SensorAnalyses(BaseModel):
    """Group analytical results by sensor identity."""

    sensor_id: str
    sensor_name: str

    analyses: list[AnalyticalResult]


class AnalysisResponse(BaseModel):
    """Represent a completed analytical snapshot."""

    schema_version: Literal["1.0"] = "1.0"

    generation: int = Field(ge=1)

    evaluation_time: AwareDatetime
    generated_at: AwareDatetime

    sensors: list[SensorAnalyses]


class AnalysisStatusResponse(BaseModel):
    """Represent periodic analytical service health."""

    schema_version: Literal["1.0"] = "1.0"

    running: bool
    refresh_in_progress: bool

    refresh_interval_seconds: float = Field(
        gt=0,
        allow_inf_nan=False,
    )

    attempt_count: int = Field(ge=0)
    success_count: int = Field(ge=0)
    failure_count: int = Field(ge=0)
    consecutive_failures: int = Field(ge=0)

    last_attempt_at: AwareDatetime | None = None
    last_success_at: AwareDatetime | None = None
    last_failure_at: AwareDatetime | None = None

    current_generation: int | None = Field(
        default=None,
        ge=1,
    )

    current_evaluation_time: AwareDatetime | None = None
    current_generated_at: AwareDatetime | None = None

    last_execution_duration_seconds: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )
