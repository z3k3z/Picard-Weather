"""
Picard Weather - Application Entry Point

Role
----
Serve as the FastAPI application composition root.

Responsibilities
----------------
- Construct application service dependencies.
- Manage analytical service startup and shutdown.
- Configure environmental data providers.
- Expose weather application API endpoints.
- Serve the compiled frontend distribution.

Requirements
------------
- Preserve existing latest-readings API behavior.
- Start periodic analytical processing at startup.
- Support orderly analytical service shutdown.
- Make analytical service dependencies available
  through application state.
- Support configurable analytical refresh intervals.
- Prevent analytical processing from executing
  directly within the HTTP asynchronous event loop.

Design Decisions
----------------
FastAPI lifespan management controls the analytical
service lifecycle.

The analytical cache and service are constructed
within the application lifespan.

The initial analytical refresh executes independently
of application startup.

Blocking worker shutdown is delegated to a separate
thread.

The analytical refresh interval can be overridden
through an environment variable.

The latest-readings provider retains its existing
independent execution model.

Constraints
-----------
The application assumes a single worker process.

The raw acquisition archive is read-only from the
application's perspective.

API routes must be registered before the root
static frontend mount.

POC Limitations
---------------
Analytical snapshots and operational state are
process-local and nonpersistent.

Multiple application workers would maintain
independent analytical services and caches.

An analytical execution cannot be forcibly
interrupted during orderly shutdown.

Migration Considerations
------------------------
Formal deployment should separate application
configuration from source code.

Distributed application deployment may require
shared analytical storage and independent
analytical service ownership.

Application composition should remain independent
of storage and analytical implementation details.
"""

import asyncio
import logging
import os

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from models import LatestReadings
from readings import LatestReadingsProvider

from analysis_cache import AnalysisCache
from analysis_config import DEFAULT_REFRESH_INTERVAL_SECONDS
from analysis_orchestrator import AnalysisOrchestrator
from analysis_service import PeriodicAnalysisService
from analysis_api import router as analysis_router
from history_api import create_history_router

from jsonl_provider import JsonlObservationProvider
from reception_provider import JsonlReceptionProvider


LOGGER = logging.getLogger(__name__)

ARCHIVE_DIR = Path("/var/lib/weather/raw")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application-owned analytical dependencies."""

    refresh_interval = float(
        os.environ.get(
            "WEATHER_ANALYSIS_REFRESH_SECONDS",
            str(DEFAULT_REFRESH_INTERVAL_SECONDS),
        )
    )

    cache = AnalysisCache()

    orchestrator = AnalysisOrchestrator(
        observation_provider=JsonlObservationProvider(
            ARCHIVE_DIR
        ),
        reception_provider=JsonlReceptionProvider(
            ARCHIVE_DIR
        ),
    )

    service = PeriodicAnalysisService(
        orchestrator=orchestrator,
        cache=cache,
        refresh_interval_seconds=refresh_interval,
    )

    app.state.analysis_cache = cache
    app.state.analysis_service = service

    service.start()

    LOGGER.info(
        "Analytical service initialized with "
        "%.2f-second refresh delay",
        refresh_interval,
    )

    try:

        yield

    finally:

        # The worker may be completing an analytical
        # refresh. Do not block the HTTP event loop
        # while waiting for orderly termination.

        await asyncio.to_thread(service.stop)

        LOGGER.info(
            "Analytical service shutdown complete"
        )


app = FastAPI(
    title="Picard Weather",
    version="0.3.0",
    lifespan=lifespan,
)


provider = LatestReadingsProvider(
    ARCHIVE_DIR
)


@app.get(
    "/api/weather/latest",
    response_model=LatestReadings,
)
def get_latest_readings() -> LatestReadings:
    return provider.get_latest()


app.include_router(analysis_router)

app.include_router(
    create_history_router(
        JsonlObservationProvider(ARCHIVE_DIR)
    )
)


frontend_dir = (
    Path(__file__).resolve().parent.parent
    / "frontend"
    / "dist"
)

app.mount(
    "/",
    StaticFiles(directory=frontend_dir, html=True),
    name="frontend",
)
