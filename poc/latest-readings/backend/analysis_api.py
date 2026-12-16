"""
Picard Weather - Analytical API Endpoints

Role
----
Expose cached analytical results and operational
service information through HTTP endpoints.

Responsibilities
----------------
- Expose the latest successful analytical snapshot.
- Expose analytical service operational information.
- Handle initial analytical snapshot unavailability.
- Apply HTTP response caching policies.
- Translate internal state through public API mappings.

Scope Boundaries
----------------
This module does not retrieve historical observations,
execute analytical algorithms, manage scheduling,
construct application dependencies or modify snapshots.

Requirements
------------
- Serve analytical results independently of processing.
- Return the latest successfully published snapshot.
- Preserve analytical results following refresh failures.
- Return HTTP 503 when no snapshot is available.
- Expose operational state before initial publication.
- Prevent HTTP caching from obscuring snapshot freshness.
- Exclude internal exception descriptions.
- Preserve public API response model validation.

Semantics
---------
An analytical HTTP response represents the latest
successful snapshot available when the cache is read.

Individual unavailable analytical results do not
constitute an HTTP request failure.

An active or failed refresh does not invalidate an
existing successful snapshot.

HTTP 503 indicates that no successful analytical
snapshot is currently available.

The operational endpoint remains available independently
of analytical snapshot availability.

HTTP 200 from the operational endpoint indicates
successful retrieval of operational information,
not necessarily a healthy analytical service.

Constraints
-----------
The application lifespan must initialize the analytical
cache and periodic analytical service.

API routes must be registered before the root static
frontend mount.

Endpoints must not initiate analytical execution.

Design Decisions
----------------
A dedicated FastAPI router separates analytical HTTP
concerns from application composition.

Application-owned dependencies are accessed through
request application state.

Explicit public response models define serialization
and validation behavior.

Cache-Control: no-store is applied to analytical
and operational responses, including HTTP 503.

POC Limitations
---------------
No client-selected result filtering is supported.

No historical analytical snapshot retrieval is supported.

No conditional HTTP requests or serialized response
caching is implemented.

Operational state and snapshot metadata are sampled
independently and may temporarily differ during
snapshot publication.

Authentication and authorization remain outside the
current local-network POC scope.

Migration Considerations
------------------------
Formal API implementation should address authentication,
authorization, compatibility management, conditional
requests and operational monitoring integration.

Operational endpoints may eventually migrate to a
common Picard system health API.
"""

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    Response,
)

from analysis_api_models import (
    AnalysisResponse,
    AnalysisStatusResponse,
)

from analysis_api_mapper import (
    map_analysis_snapshot,
    map_analysis_status,
)


router = APIRouter(
    prefix="/api/weather/analysis",
    tags=["Weather Analytics"],
)


@router.get(
    "",
    response_model=AnalysisResponse,
    responses={
        503: {
            "description": (
                "No analytical snapshot available"
            ),
        },
    },
)
def get_analysis(
    request: Request,
    response: Response,
) -> AnalysisResponse:
    """
    Return the latest successfully published
    analytical snapshot.
    """

    cache = request.app.state.analysis_cache

    snapshot = cache.get()

    if snapshot is None:

        raise HTTPException(
            status_code=503,
            detail="Analytical snapshot unavailable",
            headers={
                "Cache-Control": "no-store",
            },
        )

    response.headers["Cache-Control"] = "no-store"

    return map_analysis_snapshot(snapshot)


@router.get(
    "/status",
    response_model=AnalysisStatusResponse,
)
def get_analysis_status(
    request: Request,
    response: Response,
) -> AnalysisStatusResponse:
    """Return analytical service operational information."""

    service = request.app.state.analysis_service
    cache = request.app.state.analysis_cache

    state = service.get_state()
    snapshot = cache.get()

    response.headers["Cache-Control"] = "no-store"

    return map_analysis_status(
        state,
        snapshot,
    )
