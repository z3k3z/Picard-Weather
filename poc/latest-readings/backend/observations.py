"""
Picard Weather - Internal Observation Contracts

Role
----
Establish storage-independent contracts for retrieving
normalized environmental measurements for analytical
processing.

Responsibilities
----------------
- Define the internal representation of an observation.
- Define time-based observation retrieval criteria.
- Establish the interface implemented by observation providers.

Scope Boundaries
----------------
This module does not perform acquisition, persistence,
sensor identification, measurement normalization, retrieval,
analytical computation or presentation.

These contracts are internal to the application and are
independent of public API data contracts.

Requirements
------------
- Support multiple sensors and measurement types.
- Support time-based retrieval.
- Support optional sensor and measurement filtering.
- Support retrieval of preceding baseline observations.
- Remain independent of the underlying storage technology.

Semantics
---------
An observation represents a normalized received measurement
or a derived measurement associated with a specific sensor,
measurement identifier, unit and observation timestamp.

Derived observations retain the observation timestamp of the
received measurement from which they were calculated.

Derived measurements are identified independently of their
source measurements.

Calculated observations do not imply that additional RF
transmissions were received.

Observation timestamps returned by providers shall be
timezone-aware and normalized to UTC.

Query windows are start-inclusive and end-exclusive.

A None filter indicates no restriction. An empty filter
matches no observations.

Providers shall return observations in chronological order
and exclude redundant representations of the same observation.

When baseline retrieval is requested, the provider shall
include the latest available observation preceding the query
start for each selected sensor and measurement combination.

Missing observations shall not be synthesized or interpolated.

Constraints
-----------
Query timestamps must be timezone-aware.

Query start must precede query end.

Observation normalization and validity are the responsibility
of the provider implementation.

Design Decisions
----------------
Python dataclasses provide lightweight internal data contracts
without introducing dependencies on public API models.

Immutable observations and queries reduce the potential for
unintended mutation during analytical processing.

A structural Protocol defines the retrieval interface without
requiring provider implementations to inherit from a common
base class.

POC Limitations
---------------
Retrieval results are materialized as an in-memory list.

Query duration is not currently bounded by this contract.

Observation-level validation is not enforced by the
Observation dataclass.

Provider behavioral requirements are not enforced by
the Protocol itself and require implementation testing.

Migration Considerations
------------------------
Future providers may use relational databases, time-series
databases or other optimized persistence technologies.

Analytical algorithms should remain independent of those
storage implementation decisions.

Streaming retrieval, pagination, query resource limits and
formal measurement semantics will be evaluated during
formal application engineering.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


MeasurementValue = bool | int | float | str


@dataclass(frozen=True, slots=True)
class Observation:
    sensor_id: str
    measurement_id: str
    value: MeasurementValue
    unit: str
    observed_at: datetime


@dataclass(frozen=True, slots=True)
class ObservationQuery:
    start: datetime
    end: datetime

    sensor_ids: frozenset[str] | None = None
    measurement_ids: frozenset[str] | None = None

    include_baseline: bool = False

    def __post_init__(self) -> None:

        if (
            self.start.utcoffset() is None
            or self.end.utcoffset() is None
        ):
            raise ValueError(
                "Query timestamps must be timezone-aware"
            )

        if self.start >= self.end:
            raise ValueError(
                "Query start must precede query end"
            )


class ObservationProvider(Protocol):

    def retrieve(
        self,
        query: ObservationQuery,
    ) -> list[Observation]:
        ...
