"""
Picard Weather - HTTP API Performance Benchmark

Role
----
Characterize externally observable weather API
performance and responsiveness.

Responsibilities
----------------
- Measure HTTP request latency by endpoint.
- Measure response payload sizes.
- Exercise sequential and concurrent client requests.
- Verify analytical snapshot consistency.
- Observe API responsiveness across analytical refreshes.
- Verify analytical service operational health.

Requirements
------------
- Use the public HTTP API exclusively.
- Avoid direct access to internal analytical components.
- Support configurable client concurrency.
- Report request failures and latency percentiles.
- Preserve the running application configuration.

Semantics
---------
Request latency includes HTTP communication, application
processing, serialization and response body retrieval.

Payload size represents the received response body,
excluding HTTP headers and transport overhead.

Concurrent workloads represent controlled bursts of
requests rather than realistic client polling patterns.

Sustained sampling represents periodic requests across
multiple analytical refresh cycles.

Constraints
-----------
The benchmark requires a running weather application.

Only read-only HTTP GET requests are issued.

The default target is the development application
on local port 8086.

Design Decisions
----------------
Use Python standard-library HTTP and concurrency
facilities to avoid additional benchmark dependencies.

Separate sequential, concurrent and sustained workloads.

Perform JSON validation outside the request latency
measurement.

Use monotonic clocks for elapsed time measurements.

POC Limitations
---------------
Loopback measurements exclude physical network latency.

HTTP connections are not explicitly pooled.

The benchmark does not measure server-side resource
consumption or isolate individual sources of latency.

Observed refresh overlap is inferred from snapshot
generation changes and operational state sampling.

Short-duration testing does not establish maximum
application capacity or long-term reliability.

Migration Considerations
------------------------
Formal performance verification should incorporate
representative client devices, persistent connections,
network conditions, resource monitoring and sustained
concurrent workloads.
"""

import argparse
import json
import math
import time

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from statistics import mean, median
from urllib.request import urlopen


ENDPOINTS = (
    "/api/weather/latest",
    "/api/weather/analysis",
    "/api/weather/analysis/status",
)

ANALYSIS_PATH = ENDPOINTS[1]
STATUS_PATH = ENDPOINTS[2]


@dataclass(frozen=True, slots=True)
class RequestSample:
    """Represent one completed HTTP request."""

    endpoint: str
    duration_ms: float
    payload_bytes: int
    payload: dict


def request(base_url, endpoint):
    """Retrieve and validate one public API response."""

    started = time.perf_counter()

    with urlopen(
        base_url + endpoint,
        timeout=5,
    ) as response:

        body = response.read()
        status = response.status
        cache_control = response.headers.get(
            "Cache-Control"
        )

    duration_ms = (
        time.perf_counter() - started
    ) * 1000

    if status != 200:
        raise RuntimeError(
            f"{endpoint}: HTTP {status}"
        )

    payload = json.loads(body)

    assert payload["schema_version"] == "1.0"

    if endpoint in (ANALYSIS_PATH, STATUS_PATH):

        assert cache_control == "no-store"

    if endpoint == ANALYSIS_PATH:

        results = [
            result
            for sensor in payload["sensors"]
            for result in sensor["analyses"]
        ]

        assert len(results) == 39

        assert all(
            result["window_end"]
            == payload["evaluation_time"]
            for result in results
        )

    return RequestSample(
        endpoint=endpoint,
        duration_ms=duration_ms,
        payload_bytes=len(body),
        payload=payload,
    )


def percentile(values, fraction):
    """Calculate a nearest-rank percentile."""

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(len(ordered) * fraction) - 1,
    )

    return ordered[index]


def summarize(samples):
    """Report latency and payload statistics by endpoint."""

    print(
        f"{'Endpoint':32}"
        f"{'Count':>7}"
        f"{'Mean':>10}"
        f"{'Median':>10}"
        f"{'P95':>10}"
        f"{'Max':>10}"
        f"{'Bytes':>10}"
    )

    for endpoint in ENDPOINTS:

        selected = [
            sample
            for sample in samples
            if sample.endpoint == endpoint
        ]

        if not selected:
            continue

        durations = [
            sample.duration_ms
            for sample in selected
        ]

        sizes = [
            sample.payload_bytes
            for sample in selected
        ]

        print(
            f"{endpoint:32}"
            f"{len(selected):7d}"
            f"{mean(durations):10.3f}"
            f"{median(durations):10.3f}"
            f"{percentile(durations, 0.95):10.3f}"
            f"{max(durations):10.3f}"
            f"{mean(sizes):10.0f}"
        )


def sequential_workload(base_url, iterations):
    """Exercise individual requests without concurrency."""

    samples = []

    for _ in range(iterations):

        for endpoint in ENDPOINTS:

            samples.append(
                request(base_url, endpoint)
            )

    return samples


def concurrent_workload(base_url, clients, iterations):
    """Exercise concurrent bursts of API requests."""

    endpoints = [
        endpoint
        for _ in range(iterations)
        for endpoint in ENDPOINTS
    ]

    def execute(endpoint):

        return request(base_url, endpoint)

    with ThreadPoolExecutor(
        max_workers=clients
    ) as executor:

        return list(
            executor.map(execute, endpoints)
        )


def sustained_workload(base_url, duration, interval):
    """Sample API responsiveness across refresh cycles."""

    samples = []

    started = time.monotonic()
    deadline = started + duration

    last_generation = None
    last_payload = None

    generations = set()

    active_refresh_samples = 0

    while time.monotonic() < deadline:

        cycle_started = time.monotonic()

        for endpoint in ENDPOINTS:

            sample = request(base_url, endpoint)

            samples.append(sample)

            if endpoint == ANALYSIS_PATH:

                generation = sample.payload["generation"]

                generations.add(generation)

                if generation == last_generation:

                    # Requests within a generation must
                    # represent the same analytical snapshot.

                    assert sample.payload == last_payload

                else:

                    if last_generation is not None:

                        assert generation > last_generation

                    print(
                        f"  Elapsed: "
                        f"{time.monotonic() - started:7.2f}s | "
                        f"Generation: {generation:4d} | "
                        f"Analysis request: "
                        f"{sample.duration_ms:.3f} ms",
                        flush=True,
                    )

                last_generation = generation
                last_payload = sample.payload

            elif endpoint == STATUS_PATH:

                if sample.payload["refresh_in_progress"]:

                    active_refresh_samples += 1

        delay = interval - (
            time.monotonic() - cycle_started
        )

        remaining = deadline - time.monotonic()

        if delay > 0 and remaining > 0:

            time.sleep(min(delay, remaining))

    return (
        samples,
        generations,
        active_refresh_samples,
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--base-url",
        default="http://localhost:8086",
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=50,
    )

    parser.add_argument(
        "--clients",
        type=int,
        default=4,
    )

    parser.add_argument(
        "--duration",
        type=float,
        default=180,
    )

    parser.add_argument(
        "--sample-interval",
        type=float,
        default=0.25,
    )

    args = parser.parse_args()

    if args.iterations < 1 or args.clients < 1:
        parser.error("Counts must be positive")

    for value in (
        args.duration,
        args.sample_interval,
    ):

        if not math.isfinite(value) or value <= 0:
            parser.error(
                "Durations must be finite and positive"
            )

    base_url = args.base_url.rstrip("/")

    print("Picard Weather HTTP API Benchmark")
    print("=" * 85)

    print(f"Target:             {base_url}")
    print(f"Iterations:         {args.iterations}")
    print(f"Concurrent clients: {args.clients}")
    print(f"Sustained duration: {args.duration}s")
    print(f"Sampling interval:  {args.sample_interval}s")

    # Verify application availability before benchmarking.

    initial = request(base_url, STATUS_PATH).payload

    assert initial["running"]

    request(base_url, ANALYSIS_PATH)

    print("\nSequential workload (milliseconds)")
    print("-" * 85)

    sequential = sequential_workload(
        base_url,
        args.iterations,
    )

    summarize(sequential)

    print("\nConcurrent workload (milliseconds)")
    print("-" * 85)

    concurrent = concurrent_workload(
        base_url,
        args.clients,
        args.iterations,
    )

    summarize(concurrent)

    print("\nSustained workload")
    print("-" * 85)

    sustained, generations, active_samples = (
        sustained_workload(
            base_url,
            args.duration,
            args.sample_interval,
        )
    )

    print("\nSustained workload summary (milliseconds)")
    print("-" * 85)

    summarize(sustained)

    final = request(base_url, STATUS_PATH).payload

    failures = (
        final["failure_count"]
        - initial["failure_count"]
    )

    successes = (
        final["success_count"]
        - initial["success_count"]
    )

    total_samples = (
        len(sequential)
        + len(concurrent)
        + len(sustained)
    )

    print("\nOperational summary")
    print("-" * 85)

    print(f"Total measured requests:    {total_samples}")
    print(f"Initial generation:         {initial['current_generation']}")
    print(f"Final generation:           {final['current_generation']}")
    print(f"Observed generations:       {len(generations)}")
    print(f"Successful refreshes:       {successes}")
    print(f"Failed refreshes:           {failures}")
    print(f"Active refresh samples:     {active_samples}")
    print(f"Service running:            {final['running']}")

    assert final["running"]
    assert failures == 0

    if args.duration >= (
        final["refresh_interval_seconds"] * 2 + 1
    ):

        assert len(generations) >= 2

    print("\nPASS: API operational verification")


if __name__ == "__main__":
    main()
