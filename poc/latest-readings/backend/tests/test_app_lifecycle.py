"""
Picard Weather - Application Lifecycle Verification

Role
----
Verify application composition, lifecycle management
and integration of weather API endpoints.

Verification Requirements
-------------------------
- Initialize analytical dependencies during startup.
- Execute analytical processing automatically.
- Apply default and overridden refresh configuration.
- Reject invalid refresh configuration.
- Preserve existing latest-readings API behavior.
- Register analytical routes ahead of static content.
- Stop analytical processing during shutdown.
- Construct independent analytical service instances
  across application lifespan executions.

Semantics
---------
Analytical service ownership belongs to the application
lifespan rather than the module import lifecycle.

Initial analytical execution is asynchronous relative
to application startup.

Application shutdown permits active analytical
processing to complete.

Each application lifespan creates a new analytical
service and cache.

Constraints
-----------
Tests substitute synthetic historical retrieval providers.

The actual analytical orchestrator, periodic service,
cache, mapper and HTTP endpoints are retained.

No live acquisition archive or running HTTP server
is required.

The existing compiled frontend directory must exist
because the application registers its static mount
during module import.

Design Decisions
----------------
FastAPI TestClient executes the actual application
lifespan.

Synthetic providers replace storage-specific retrieval.

Bounded polling accommodates asynchronous initial
snapshot publication.

Application configuration is isolated using pytest
environment variable substitution.

POC Limitations
---------------
Tests assume sequential execution against the
module-level FastAPI application instance.

Lifecycle tests depend on actual thread scheduling.

Static frontend verification requires an existing
compiled frontend distribution.

Tests do not characterize real network latency,
production archive performance or long-term operation.

Migration Considerations
------------------------
Formal application engineering may introduce an
application factory, explicit dependency injection
and independently configurable frontend paths.

Lifecycle verification should eventually address
distributed application workers, external analytical
storage and coordinated shutdown.
"""

import time

import pytest

from fastapi.testclient import TestClient

import main

from models import LatestReadings


ANALYSIS_PATH = "/api/weather/analysis"
STATUS_PATH = "/api/weather/analysis/status"
LATEST_PATH = "/api/weather/latest"

REFRESH_VARIABLE = "WEATHER_ANALYSIS_REFRESH_SECONDS"


class SyntheticObservationProvider:
    """Supply an empty but successfully retrieved history."""

    def __init__(self, archive_dir):

        self.archive_dir = archive_dir

    def retrieve(self, query):

        return []


class SyntheticReceptionProvider:
    """Supply an empty but successfully retrieved event history."""

    def __init__(self, archive_dir):

        self.archive_dir = archive_dir

    def retrieve(self, query):

        return []


class SyntheticLatestReadingsProvider:
    """Supply a deterministic latest-readings response."""

    def get_latest(self):

        return LatestReadings(
            schema_version="1.0",
            sensors=[],
        )


@pytest.fixture(autouse=True)
def isolate_dependencies(monkeypatch):
    """Prevent application tests from accessing the live archive."""

    monkeypatch.delenv(
        REFRESH_VARIABLE,
        raising=False,
    )

    monkeypatch.setattr(
        main,
        "JsonlObservationProvider",
        SyntheticObservationProvider,
    )

    monkeypatch.setattr(
        main,
        "JsonlReceptionProvider",
        SyntheticReceptionProvider,
    )

    monkeypatch.setattr(
        main,
        "provider",
        SyntheticLatestReadingsProvider(),
    )


def wait_for_snapshot(cache, generation=1, timeout=5):
    """Wait for a completed analytical snapshot."""

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        snapshot = cache.get()

        if (
            snapshot is not None
            and snapshot.generation >= generation
        ):

            return snapshot

        time.sleep(0.005)

    pytest.fail(
        "Expected analytical snapshot was not published"
    )


def wait_for_success(service, count=1, timeout=5):
    """Wait for operational state to record publication."""

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        state = service.get_state()

        if state.success_count >= count:

            return state

        time.sleep(0.005)

    pytest.fail(
        "Expected successful refresh was not recorded"
    )


def test_application_metadata():

    assert main.app.title == "Picard Weather"
    assert main.app.version == "0.3.0"


def test_worker_inactive_outside_lifespan():

    # A previously executed lifespan may leave its
    # dependency references attached to app.state.

    service = getattr(
        main.app.state,
        "analysis_service",
        None,
    )

    if service is not None:

        assert not service.get_state().running

        assert not (
            service.get_state().refresh_in_progress
        )


def test_application_startup():

    with TestClient(main.app):

        service = main.app.state.analysis_service
        cache = main.app.state.analysis_cache

        assert service.get_state().running

        snapshot = wait_for_snapshot(cache)

        assert snapshot.generation == 1
        assert len(snapshot.results) == 39


def test_default_refresh_configuration():

    with TestClient(main.app):

        service = main.app.state.analysis_service

        assert (
            service.get_state()
            .refresh_interval_seconds
            == 60
        )


def test_refresh_configuration_override(monkeypatch):

    monkeypatch.setenv(
        REFRESH_VARIABLE,
        "12.5",
    )

    with TestClient(main.app):

        service = main.app.state.analysis_service

        assert (
            service.get_state()
            .refresh_interval_seconds
            == 12.5
        )


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "-1",
        "nan",
        "inf",
        "-inf",
        "invalid",
    ],
)
def test_invalid_refresh_configuration(
    monkeypatch, value
):

    monkeypatch.setenv(
        REFRESH_VARIABLE,
        value,
    )

    with pytest.raises(ValueError):

        with TestClient(main.app):

            pytest.fail(
                "Invalid configuration permitted startup"
            )


def test_initial_analytical_workload():

    with TestClient(main.app):

        cache = main.app.state.analysis_cache

        snapshot = wait_for_snapshot(cache)

        assert len(snapshot.results) == 39

        assert all(
            result.window_end
            == snapshot.evaluation_time
            for result in snapshot.results
        )

        # Empty synthetic providers should produce
        # unavailable environmental results without
        # causing a workload execution failure.

        environmental = [
            result
            for result in snapshot.results
            if result.measurement_id != "reception"
        ]

        assert len(environmental) == 15

        assert all(
            result.status.value == "insufficient_data"
            and result.value is None
            for result in environmental
        )


def test_periodic_analytical_execution(monkeypatch):

    monkeypatch.setenv(
        REFRESH_VARIABLE,
        "0.05",
    )

    with TestClient(main.app):

        service = main.app.state.analysis_service
        cache = main.app.state.analysis_cache

        snapshot = wait_for_snapshot(
            cache,
            generation=3,
        )

        assert snapshot.generation >= 3

        state = wait_for_success(
            service,
            count=3,
        )

        assert state.failure_count == 0


def test_analytical_endpoint_integration():

    with TestClient(main.app) as client:

        cache = main.app.state.analysis_cache

        snapshot = wait_for_snapshot(cache)

        response = client.get(ANALYSIS_PATH)

        assert response.status_code == 200

        assert (
            response.headers["Cache-Control"]
            == "no-store"
        )

        payload = response.json()

        assert payload["schema_version"] == "1.0"
        assert payload["generation"] == snapshot.generation

        counts = {
            sensor["sensor_id"]: len(sensor["analyses"])
            for sensor in payload["sensors"]
        }

        assert counts == {
            "WS02": 21,
            "WS04": 18,
        }


def test_operational_endpoint_integration():

    with TestClient(main.app) as client:

        service = main.app.state.analysis_service

        wait_for_success(service)

        response = client.get(STATUS_PATH)

        assert response.status_code == 200

        payload = response.json()

        assert payload["running"] is True
        assert payload["success_count"] == 1
        assert payload["failure_count"] == 0
        assert payload["current_generation"] == 1

        assert "last_error" not in payload


def test_latest_readings_endpoint_preserved():

    with TestClient(main.app) as client:

        response = client.get(LATEST_PATH)

        assert response.status_code == 200

        assert response.json() == {
            "schema_version": "1.0",
            "sensors": [],
        }


def test_static_frontend_integration():

    with TestClient(main.app) as client:

        response = client.get("/")

        assert response.status_code == 200

        assert response.headers[
            "Content-Type"
        ].startswith("text/html")


def test_api_routes_not_intercepted_by_static_mount():

    with TestClient(main.app) as client:

        wait_for_snapshot(
            main.app.state.analysis_cache
        )

        for path in (
            LATEST_PATH,
            ANALYSIS_PATH,
            STATUS_PATH,
        ):

            response = client.get(path)

            assert response.status_code == 200

            assert response.headers[
                "Content-Type"
            ].startswith("application/json")


def test_openapi_registration():

    with TestClient(main.app) as client:

        response = client.get("/openapi.json")

        assert response.status_code == 200

        paths = response.json()["paths"]

        for path in (
            LATEST_PATH,
            ANALYSIS_PATH,
            STATUS_PATH,
        ):

            assert path in paths
            assert "get" in paths[path]


def test_application_shutdown():

    with TestClient(main.app):

        service = main.app.state.analysis_service
        cache = main.app.state.analysis_cache

        snapshot = wait_for_snapshot(cache)

        wait_for_success(service)

        assert service.get_state().running

    state = service.get_state()

    assert not state.running
    assert not state.refresh_in_progress

    assert state.failure_count == 0

    assert state.attempt_count == (
        state.success_count
    )

    assert cache.get() is snapshot


def test_independent_application_lifespans():

    with TestClient(main.app):

        first_service = main.app.state.analysis_service
        first_cache = main.app.state.analysis_cache

        first_snapshot = wait_for_snapshot(first_cache)

        assert first_snapshot.generation == 1

    assert not first_service.get_state().running

    with TestClient(main.app):

        second_service = main.app.state.analysis_service
        second_cache = main.app.state.analysis_cache

        second_snapshot = wait_for_snapshot(second_cache)

        assert second_service is not first_service
        assert second_cache is not first_cache

        assert second_snapshot.generation == 1

        assert second_snapshot is not first_snapshot

        assert not first_service.get_state().running

    assert not second_service.get_state().running

    assert first_cache.get() is first_snapshot
    assert second_cache.get() is second_snapshot
