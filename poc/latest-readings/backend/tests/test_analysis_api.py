"""
Picard Weather - Analytical HTTP API Verification

Role
----
Verify externally observable HTTP behavior of the
analytical and operational API endpoints.

Verification Requirements
-------------------------
- Return successfully published analytical snapshots.
- Report initial snapshot unavailability using HTTP 503.
- Preserve unavailable individual analytical results.
- Serve retained snapshots during refresh failures.
- Serve retained snapshots during active refreshes.
- Expose newly published analytical generations.
- Apply HTTP response caching policies.
- Expose operational state independently of snapshot
  availability.
- Exclude internal exception descriptions.
- Prevent HTTP requests from initiating analytical
  execution.
- Represent public contracts in the OpenAPI schema.

Semantics
---------
HTTP 200 indicates successful retrieval of an analytical
snapshot, not validity of every analytical result.

HTTP 503 indicates that no successful analytical
snapshot is available.

A failed analytical refresh does not invalidate an
existing successfully published snapshot.

The operational endpoint reports service state rather
than expressing service health through HTTP status.

Constraints
-----------
Tests use an isolated FastAPI application and synthetic
analytical results.

No production archive, external network connection,
periodic worker or running HTTP server is required.

Scope Boundaries
----------------
These tests verify analytical router behavior.

Application composition, lifespan management and
static frontend route precedence are verified
separately.

Design Decisions
----------------
Use the actual analytical router and snapshot cache.

Supply operational state through a synthetic service.

Do not provide historical retrieval or analytical
execution dependencies to the isolated application.

This verifies that endpoint execution does not require
access to those components.

POC Limitations
---------------
Tests do not characterize actual network latency,
authentication, distributed service consistency or
concurrent HTTP request performance.

Migration Considerations
------------------------
HTTP regression tests should remain independent of
underlying persistence and analytical implementations.

Formal verification should incorporate access control,
conditional requests, compatibility management and
concurrent application workloads.
"""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from analysis_api import router
from analysis_cache import AnalysisCache

from analysis_models import (
    AnalysisResult,
    AnalysisStatus,
)

from analysis_service import AnalysisServiceState


ANALYSIS_PATH = "/api/weather/analysis"
STATUS_PATH = "/api/weather/analysis/status"


END = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)

GENERATED_AT = END + timedelta(milliseconds=240)


class SyntheticAnalysisService:
    """Expose controlled operational state without a worker."""

    def __init__(self):

        self.state = AnalysisServiceState(
            refresh_interval_seconds=60,
        )

    def get_state(self):

        return self.state


def make_result(**overrides):
    """Construct a deterministic analytical result."""

    fields = {
        "sensor_id": "WS02",
        "measurement_id": "temperature",
        "analysis_id": "maximum",
        "value": 68.2,
        "unit": "F",
        "window_start": END - timedelta(hours=24),
        "window_end": END,
        "calculated_at": GENERATED_AT,
        "observation_count": 100,
        "status": AnalysisStatus.VALID,
    }

    fields.update(overrides)

    return AnalysisResult(**fields)


def publish(cache, *, results=None, evaluation_time=END):
    """Publish a synthetic successful analytical workload."""

    generated_at = (
        evaluation_time + timedelta(milliseconds=240)
    )

    if results is None:

        results = (
            make_result(
                window_start=(
                    evaluation_time - timedelta(hours=24)
                ),
                window_end=evaluation_time,
                calculated_at=generated_at,
            ),
        )

    return cache.publish(
        evaluation_time=evaluation_time,
        generated_at=generated_at,
        execution_duration_seconds=0.24,
        results=results,
    )


@pytest.fixture
def application():
    """Construct an isolated application and dependencies."""

    app = FastAPI()

    cache = AnalysisCache()

    service = SyntheticAnalysisService()

    app.state.analysis_cache = cache
    app.state.analysis_service = service

    app.include_router(router)

    with TestClient(app) as client:

        yield client, cache, service


def test_uninitialized_analysis_unavailable(application):

    client, cache, _ = application

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Analytical snapshot unavailable",
    }

    assert response.headers["Cache-Control"] == "no-store"

    assert cache.get() is None


def test_initial_refresh_in_progress(application):

    client, _, service = application

    service.state = replace(
        service.state,
        running=True,
        refresh_in_progress=True,
        attempt_count=1,
        last_attempt_at=END,
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 503


def test_initial_refresh_failure(application):

    client, _, service = application

    service.state = replace(
        service.state,
        running=True,
        attempt_count=1,
        failure_count=1,
        consecutive_failures=1,
        last_failure_at=GENERATED_AT,
        last_error="Synthetic archive failure",
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 503

    assert "Synthetic archive failure" not in response.text


def test_available_analytical_snapshot(application):

    client, cache, _ = application

    snapshot = publish(cache)

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 200

    assert response.headers["Cache-Control"] == "no-store"

    payload = response.json()

    assert payload["schema_version"] == "1.0"
    assert payload["generation"] == snapshot.generation

    assert len(payload["sensors"]) == 1

    sensor = payload["sensors"][0]

    assert sensor["sensor_id"] == "WS02"

    assert sensor["sensor_name"] == (
        "Outdoor Weather Station"
    )

    assert len(sensor["analyses"]) == 1

    result = sensor["analyses"][0]

    assert result["measurement_id"] == "temperature"
    assert result["analysis_id"] == "maximum"
    assert result["value"] == 68.2
    assert result["unit"] == "F"
    assert result["status"] == "valid"
    assert result["window_seconds"] == 86400
    assert result["observation_count"] == 100


def test_analytical_timestamp_serialization(application):

    client, cache, _ = application

    snapshot = publish(cache)

    payload = client.get(ANALYSIS_PATH).json()

    assert datetime.fromisoformat(
        payload["evaluation_time"]
    ) == snapshot.evaluation_time

    assert datetime.fromisoformat(
        payload["generated_at"]
    ) == snapshot.generated_at

    result = payload["sensors"][0]["analyses"][0]

    assert result["window_end"] == (
        payload["evaluation_time"]
    )


@pytest.mark.parametrize(
    "status",
    [
        AnalysisStatus.INSUFFICIENT_DATA,
        AnalysisStatus.STALE_DATA,
        AnalysisStatus.NOT_APPLICABLE,
        AnalysisStatus.INVALID_DATA,
    ],
)
def test_unavailable_individual_result(
    application, status
):

    client, cache, _ = application

    publish(
        cache,
        results=(
            make_result(),
            make_result(
                analysis_id="trend",
                value=None,
                status=status,
                observation_count=0,
                unit="",
                window_start=(
                    END - timedelta(minutes=10)
                ),
            ),
        ),
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 200

    results = response.json()["sensors"][0]["analyses"]

    assert len(results) == 2

    assert results[1]["value"] is None
    assert results[1]["status"] == status.value


def test_multiple_reporting_windows(application):

    client, cache, _ = application

    publish(
        cache,
        results=(
            make_result(
                measurement_id="reception",
                analysis_id="reception_reliability",
                value=50,
                unit="%",
                window_start=(
                    END - timedelta(minutes=10)
                ),
            ),
            make_result(
                measurement_id="reception",
                analysis_id="reception_reliability",
                value=75,
                unit="%",
            ),
        ),
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 200

    results = response.json()["sensors"][0]["analyses"]

    assert [
        result["window_seconds"]
        for result in results
    ] == [600, 86400]

    assert [
        result["value"]
        for result in results
    ] == [50, 75]


def test_failed_refresh_preserves_http_response(application):

    client, cache, service = application

    snapshot = publish(cache)

    original = client.get(ANALYSIS_PATH).json()

    service.state = replace(
        service.state,
        running=True,
        attempt_count=2,
        success_count=1,
        failure_count=1,
        consecutive_failures=1,
        last_success_at=snapshot.generated_at,
        last_failure_at=END + timedelta(seconds=60),
        last_error="Synthetic refresh failure",
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 200
    assert response.json() == original

    assert cache.get() is snapshot


def test_active_refresh_serves_previous_snapshot(application):

    client, cache, service = application

    snapshot = publish(cache)

    original = client.get(ANALYSIS_PATH).json()

    service.state = replace(
        service.state,
        running=True,
        refresh_in_progress=True,
        attempt_count=2,
        success_count=1,
        last_success_at=snapshot.generated_at,
    )

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 200
    assert response.json() == original

    assert cache.get() is snapshot


def test_successful_refresh_exposes_new_generation(application):

    client, cache, _ = application

    first = publish(cache)

    first_payload = client.get(ANALYSIS_PATH).json()

    second = publish(
        cache,
        evaluation_time=END + timedelta(seconds=60),
    )

    second_payload = client.get(ANALYSIS_PATH).json()

    assert first_payload["generation"] == first.generation
    assert second_payload["generation"] == second.generation

    assert second_payload["generation"] == 2

    assert (
        second_payload["evaluation_time"]
        != first_payload["evaluation_time"]
    )


def test_repeated_requests_do_not_modify_state(application):

    client, cache, service = application

    snapshot = publish(cache)

    initial_state = service.get_state()

    expected = client.get(ANALYSIS_PATH).json()

    for _ in range(10):

        response = client.get(ANALYSIS_PATH)

        assert response.status_code == 200
        assert response.json() == expected

        assert client.get(STATUS_PATH).status_code == 200

    assert cache.get() is snapshot
    assert cache.get().generation == 1

    assert service.get_state() is initial_state


def test_uninitialized_operational_endpoint(application):

    client, _, _ = application

    response = client.get(STATUS_PATH)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"

    payload = response.json()

    assert payload["schema_version"] == "1.0"
    assert payload["running"] is False
    assert payload["refresh_in_progress"] is False

    assert payload["refresh_interval_seconds"] == 60

    assert payload["attempt_count"] == 0
    assert payload["success_count"] == 0
    assert payload["failure_count"] == 0
    assert payload["consecutive_failures"] == 0

    assert payload["current_generation"] is None
    assert payload["current_evaluation_time"] is None
    assert payload["current_generated_at"] is None

    assert payload["last_execution_duration_seconds"] is None


def test_active_operational_endpoint(application):

    client, cache, service = application

    snapshot = publish(cache)

    service.state = replace(
        service.state,
        running=True,
        attempt_count=1,
        success_count=1,
        last_attempt_at=END,
        last_success_at=snapshot.generated_at,
    )

    response = client.get(STATUS_PATH)

    assert response.status_code == 200

    payload = response.json()

    assert payload["running"] is True
    assert payload["refresh_in_progress"] is False

    assert payload["attempt_count"] == 1
    assert payload["success_count"] == 1
    assert payload["failure_count"] == 0

    assert payload["current_generation"] == 1

    assert payload["last_execution_duration_seconds"] == 0.24

    assert datetime.fromisoformat(
        payload["current_evaluation_time"]
    ) == snapshot.evaluation_time

    assert datetime.fromisoformat(
        payload["current_generated_at"]
    ) == snapshot.generated_at


def test_operational_endpoint_after_initial_failure(
    application,
):

    client, _, service = application

    service.state = replace(
        service.state,
        running=True,
        attempt_count=1,
        failure_count=1,
        consecutive_failures=1,
        last_failure_at=GENERATED_AT,
        last_error="Synthetic execution failure",
    )

    response = client.get(STATUS_PATH)

    assert response.status_code == 200

    payload = response.json()

    assert payload["failure_count"] == 1
    assert payload["consecutive_failures"] == 1

    assert payload["current_generation"] is None
    assert payload["last_success_at"] is None


def test_operational_endpoint_with_retained_snapshot(
    application,
):

    client, cache, service = application

    snapshot = publish(cache)

    service.state = replace(
        service.state,
        running=True,
        attempt_count=3,
        success_count=1,
        failure_count=2,
        consecutive_failures=2,
        last_success_at=snapshot.generated_at,
        last_failure_at=END + timedelta(seconds=120),
    )

    response = client.get(STATUS_PATH)

    assert response.status_code == 200

    payload = response.json()

    assert payload["attempt_count"] == 3
    assert payload["success_count"] == 1
    assert payload["failure_count"] == 2
    assert payload["consecutive_failures"] == 2

    assert payload["current_generation"] == 1


def test_internal_exception_description_excluded(application):

    client, _, service = application

    service.state = replace(
        service.state,
        last_error="Sensitive internal exception details",
    )

    response = client.get(STATUS_PATH)

    assert response.status_code == 200

    assert "last_error" not in response.json()

    assert (
        service.state.last_error
        not in response.text
    )


@pytest.mark.parametrize(
    "path",
    [ANALYSIS_PATH, STATUS_PATH],
)
def test_successful_response_caching_policy(
    application, path
):

    client, cache, _ = application

    publish(cache)

    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


def test_unavailable_response_caching_policy(application):

    client, _, _ = application

    response = client.get(ANALYSIS_PATH)

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "path",
    [ANALYSIS_PATH, STATUS_PATH],
)
@pytest.mark.parametrize(
    "method",
    ["POST", "PUT", "DELETE", "PATCH"],
)
def test_unsupported_http_methods(application, path, method):

    client, _, _ = application

    response = client.request(method, path)

    assert response.status_code == 405


def test_unknown_analytical_endpoint(application):

    client, _, _ = application

    response = client.get(
        ANALYSIS_PATH + "/unknown"
    )

    assert response.status_code == 404


def test_openapi_contract_registration(application):

    client, _, _ = application

    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    paths = schema["paths"]

    assert ANALYSIS_PATH in paths
    assert STATUS_PATH in paths

    analytical = paths[ANALYSIS_PATH]["get"]

    operational = paths[STATUS_PATH]["get"]

    assert "200" in analytical["responses"]
    assert "503" in analytical["responses"]

    assert "200" in operational["responses"]

    models = schema["components"]["schemas"]

    assert "AnalysisResponse" in models
    assert "AnalysisStatusResponse" in models

    assert "AnalyticalResult" in models
    assert "SensorAnalyses" in models

    assert "last_error" not in (
        models["AnalysisStatusResponse"]["properties"]
    )
