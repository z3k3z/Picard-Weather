"""
Picard Weather - Backend Analytics Performance Benchmark

Role
----
Characterize the computational and storage retrieval
costs of the backend analytical subsystem.

Responsibilities
----------------
- Measure environmental observation retrieval time.
- Measure reception event retrieval time.
- Measure analytical processing time by category.
- Measure complete analytical refresh duration.
- Report CPU consumption and peak process memory.
- Report applicable archive volume.

Requirements
------------
- Exercise representative application analytical workloads.
- Reuse retrieved observations across analytical operations.
- Separate retrieval costs from analytical processing costs.
- Support repeated benchmark execution.
- Preserve the acquisition archive.

Semantics
---------
Wall-clock duration includes processing, filesystem access
and operating system scheduling delays.

CPU time represents processor time consumed by the
benchmark process.

Peak resident memory represents the process lifetime
high-water mark, not incremental analytical allocation.

All benchmark iterations use the same analytical window
boundaries to improve comparability.

Constraints
-----------
This utility executes against the live acquisition archive.

The archive may receive new records during benchmarking.

Operating system filesystem caching may influence results.

The benchmark assumes execution on Linux, where resource
usage reports maximum resident memory in KiB.

Scope Boundaries
----------------
This utility does not benchmark HTTP serialization,
network transmission, browser rendering or concurrent
client requests.

It does not modify production services or archive data.

POC Limitations
---------------
Cold filesystem cache conditions are not controlled.

The workload represents the currently configured sensors
and analytical operations.

Peak memory cannot be attributed to individual processing
stages.

Migration Considerations
------------------------
Retain equivalent workloads when evaluating optimized
working archive providers, indexing strategies, ingestion
pipelines and historical aggregation.

Formal performance testing should incorporate sustained
workloads, concurrent access, archive growth, ingestion
latency and resource consumption over time.
"""

import argparse
import resource
import time

from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median

from analysis_models import AnalysisQuery

from observations import ObservationQuery
from jsonl_provider import JsonlObservationProvider

from reception_provider import (
    ReceptionQuery,
    JsonlReceptionProvider,
)

from scalar_analysis import analyze_scalar

from trend_analysis import (
    analyze_trend,
    TREND_CONFIGURATIONS,
)

from reception_analysis import analyze_reception


ARCHIVE = Path("/var/lib/weather/raw")

SCALAR_MEASUREMENTS = (
    ("WS02", "temperature", "F"),
    ("WS02", "humidity", "%"),
    ("WS02", "wind_speed", "km/h"),
    ("WS04", "temperature", "F"),
    ("WS04", "humidity", "%"),
)

SENSOR_CADENCES = {
    "WS02": 18.75,
    "WS04": 16.0,
}

RECEPTION_OPERATIONS = (
    "expected_transmission_interval",
    "expected_transmission_count",
    "received_transmission_count",
    "reception_reliability",
    "mean_reception_interval",
    "maximum_reception_gap",
)


def benchmark_iteration(end):
    """Execute one representative analytical refresh."""

    timings = {}

    start = end - timedelta(hours=24)

    total_start = time.perf_counter()
    cpu_start = time.process_time()

    # Environmental observation retrieval.

    stage_start = time.perf_counter()

    observations = JsonlObservationProvider(
        ARCHIVE
    ).retrieve(
        ObservationQuery(
            start=start,
            end=end,
            measurement_ids=frozenset({
                "temperature",
                "humidity",
                "wind_speed",
            }),
        )
    )

    timings["observation_retrieval"] = (
        time.perf_counter() - stage_start
    )

    # Reception event retrieval.

    stage_start = time.perf_counter()

    events = JsonlReceptionProvider(
        ARCHIVE
    ).retrieve(
        ReceptionQuery(
            start=start,
            end=end,
        )
    )

    timings["reception_retrieval"] = (
        time.perf_counter() - stage_start
    )

    results = []

    # Rolling 24-hour scalar extrema.

    stage_start = time.perf_counter()

    for sensor_id, measurement_id, unit in SCALAR_MEASUREMENTS:

        for operation in ("minimum", "maximum"):

            results.append(
                analyze_scalar(
                    AnalysisQuery(
                        sensor_id=sensor_id,
                        measurement_id=measurement_id,
                        analysis_id=operation,
                        start=start,
                        end=end,
                    ),
                    observations,
                )
            )

    timings["scalar_analysis"] = (
        time.perf_counter() - stage_start
    )

    # Measurement-specific trend analysis.

    stage_start = time.perf_counter()

    for sensor_id, measurement_id, unit in SCALAR_MEASUREMENTS:

        config = TREND_CONFIGURATIONS[
            (measurement_id, unit)
        ]

        results.append(
            analyze_trend(
                AnalysisQuery(
                    sensor_id=sensor_id,
                    measurement_id=measurement_id,
                    analysis_id="trend",
                    start=end - timedelta(
                        seconds=config.window_seconds
                    ),
                    end=end,
                ),
                observations,
            )
        )

    timings["trend_analysis"] = (
        time.perf_counter() - stage_start
    )

    # Short-term and long-term reception statistics.

    stage_start = time.perf_counter()

    for duration in (
        timedelta(minutes=10),
        timedelta(hours=24),
    ):

        for sensor_id, cadence in SENSOR_CADENCES.items():

            for operation in RECEPTION_OPERATIONS:

                results.append(
                    analyze_reception(
                        AnalysisQuery(
                            sensor_id=sensor_id,
                            measurement_id="reception",
                            analysis_id=operation,
                            start=end - duration,
                            end=end,
                        ),
                        events,
                        expected_interval_seconds=cadence,
                    )
                )

    timings["reception_analysis"] = (
        time.perf_counter() - stage_start
    )

    timings["total"] = (
        time.perf_counter() - total_start
    )

    timings["cpu"] = (
        time.process_time() - cpu_start
    )

    timings["peak_memory_mb"] = (
        resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss / 1024
    )

    timings["observation_count"] = len(observations)
    timings["reception_event_count"] = len(events)
    timings["analysis_result_count"] = len(results)

    return timings


def main():
    """Execute repeated benchmarks and summarize results."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--iterations",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    if args.iterations < 1:
        parser.error("Iterations must be positive")

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=24)

    archive_files = []

    for path in sorted(ARCHIVE.glob("*.jsonl")):

        try:
            archive_date = datetime.fromisoformat(
                path.stem
            ).date()
        except ValueError:
            continue

        if start.date() <= archive_date <= end.date():
            archive_files.append(path)

    archive_bytes = sum(
        path.stat().st_size
        for path in archive_files
    )

    print("Picard Weather Analytics Benchmark")
    print("=" * 55)

    print(f"Window start: {start}")
    print(f"Window end:   {end}")
    print(f"Iterations:   {args.iterations}")
    print(f"Archive files: {len(archive_files)}")
    print(f"Applicable file volume: {archive_bytes:,} bytes")
    print()

    iterations = []

    for index in range(args.iterations):

        result = benchmark_iteration(end)

        iterations.append(result)

        print(
            f"Iteration {index + 1}: "
            f"wall={result['total']:.4f}s, "
            f"cpu={result['cpu']:.4f}s, "
            f"peak RSS={result['peak_memory_mb']:.2f} MiB"
        )

    print("\nWorkload")
    print("-" * 55)

    last = iterations[-1]

    print(
        f"Observations: "
        f"{last['observation_count']:,}"
    )

    print(
        f"Reception events: "
        f"{last['reception_event_count']:,}"
    )

    print(
        f"Analytical results: "
        f"{last['analysis_result_count']:,}"
    )

    print("\nTiming summary (milliseconds)")
    print("-" * 76)

    print(
        f"{'Stage':27}"
        f"{'Min':>11}"
        f"{'Mean':>11}"
        f"{'Median':>11}"
        f"{'Max':>11}"
    )

    for stage in (
        "observation_retrieval",
        "reception_retrieval",
        "scalar_analysis",
        "trend_analysis",
        "reception_analysis",
        "total",
        "cpu",
    ):

        values = [
            result[stage] * 1000
            for result in iterations
        ]

        print(
            f"{stage:27}"
            f"{min(values):11.2f}"
            f"{mean(values):11.2f}"
            f"{median(values):11.2f}"
            f"{max(values):11.2f}"
        )

    print(
        f"\nPeak process RSS: "
        f"{last['peak_memory_mb']:.2f} MiB"
    )

    average_cpu = mean(
        result["cpu"]
        for result in iterations
    )

    print("\nProjected analytical refresh CPU consumption")
    print("-" * 55)

    for interval in (15, 30, 60, 120, 300):

        utilization = (
            average_cpu / interval * 100
        )

        print(
            f"Every {interval:3}s: "
            f"{utilization:6.3f}% of one CPU core"
        )


if __name__ == "__main__":
    main()
