"""
Picard Weather - Periodic Analysis Service Benchmark

Role
----
Characterize sustained operational performance of the
integrated periodic analytical subsystem.

Responsibilities
----------------
- Exercise periodic analytical processing.
- Measure snapshot generation consistency.
- Measure analytical execution durations.
- Measure actual refresh intervals.
- Measure process CPU consumption.
- Observe resident memory consumption over time.
- Report operational failures and result availability.
- Verify orderly shutdown.

Requirements
------------
- Exercise the production-equivalent analytical workload.
- Support configurable benchmark duration and refresh delay.
- Preserve continuous acquisition and existing services.
- Observe analytical snapshots without modifying them.
- Report resource consumption independently of HTTP traffic.

Semantics
---------
CPU utilization is expressed relative to one logical CPU.

Current resident memory is obtained from Linux procfs.

Peak resident memory represents the process lifetime
high-water mark.

Refresh intervals are measured between observed snapshot
evaluation timestamps.

Analytical result availability is distinct from
successful analytical workload execution.

Constraints
-----------
This benchmark executes against the live acquisition
archive and assumes a Linux environment.

The acquisition archive may change during execution.

The benchmark process is independent of existing
application service processes.

Design Decisions
----------------
Use the actual analytical orchestrator, cache and
periodic service rather than duplicating their behavior.

Sample resource consumption during operation to
identify observable memory growth.

Preserve production-equivalent refresh configuration
unless explicitly overridden.

POC Limitations
---------------
This benchmark does not include HTTP request processing,
serialization or frontend activity.

Observed memory growth does not independently establish
the presence of a memory leak.

A short-duration benchmark cannot establish long-term
operational reliability.

Migration Considerations
------------------------
Retain equivalent operational benchmarks when introducing
optimized persistence, containerization and distributed
analytical processing.

Formal verification should include extended endurance
testing, concurrent application workloads and system-wide
resource monitoring.
"""

import argparse
import logging
import math
import resource
import time

from collections import Counter
from pathlib import Path
from statistics import mean, median

from analysis_cache import AnalysisCache
from analysis_config import DEFAULT_REFRESH_INTERVAL_SECONDS
from analysis_orchestrator import AnalysisOrchestrator
from analysis_service import PeriodicAnalysisService

from jsonl_provider import JsonlObservationProvider
from reception_provider import JsonlReceptionProvider


ARCHIVE = Path("/var/lib/weather/raw")


def current_rss_mib() -> float:
    """Return current Linux process resident memory."""

    with open("/proc/self/status") as status:

        for line in status:

            if line.startswith("VmRSS:"):

                return int(line.split()[1]) / 1024

    raise RuntimeError("Unable to determine process RSS")


def peak_rss_mib() -> float:
    """Return Linux process lifetime peak resident memory."""

    return (
        resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss / 1024
    )


def print_statistics(label, values, unit):
    """Summarize a collection of benchmark measurements."""

    if not values:

        print(f"{label}: unavailable")
        return

    print(
        f"{label}: "
        f"min={min(values):.3f}, "
        f"mean={mean(values):.3f}, "
        f"median={median(values):.3f}, "
        f"max={max(values):.3f} {unit}"
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--duration",
        type=float,
        default=600,
        help="Benchmark duration in seconds",
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_REFRESH_INTERVAL_SECONDS,
        help="Analytical refresh delay in seconds",
    )

    args = parser.parse_args()

    for name, value in (
        ("duration", args.duration),
        ("interval", args.interval),
    ):

        if not math.isfinite(value) or value <= 0:

            parser.error(
                f"{name} must be finite and positive"
            )

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    orchestrator = AnalysisOrchestrator(
        observation_provider=JsonlObservationProvider(
            ARCHIVE
        ),
        reception_provider=JsonlReceptionProvider(
            ARCHIVE
        ),
    )

    cache = AnalysisCache()

    service = PeriodicAnalysisService(
        orchestrator=orchestrator,
        cache=cache,
        refresh_interval_seconds=args.interval,
    )

    initial_rss = current_rss_mib()

    durations = []
    refresh_intervals = []
    memory_samples = [initial_rss]

    last_generation = 0
    last_evaluation = None

    print("Picard Weather Periodic Analysis Benchmark")
    print("=" * 65)
    print(f"Duration:         {args.duration:.1f} seconds")
    print(f"Refresh delay:    {args.interval:.1f} seconds")
    print(f"Initial RSS:      {initial_rss:.2f} MiB")
    print()

    print(
        f"{'Gen':>4} "
        f"{'Elapsed':>10} "
        f"{'Exec ms':>10} "
        f"{'RSS MiB':>10} "
        f"{'Valid':>7} "
        f"{'Other':>7} "
        f"{'Results':>8}"
    )

    started = time.monotonic()
    cpu_started = time.process_time()

    def observe_snapshot():
        """Record each newly observed snapshot once."""

        nonlocal last_generation
        nonlocal last_evaluation

        snapshot = cache.get()

        if snapshot is None:
            return

        if snapshot.generation == last_generation:
            return

        if snapshot.generation != last_generation + 1:

            raise RuntimeError(
                "One or more snapshot generations "
                "were not observed"
            )

        duration_ms = (
            snapshot.execution_duration_seconds * 1000
        )

        durations.append(duration_ms)

        if last_evaluation is not None:

            refresh_intervals.append(
                (
                    snapshot.evaluation_time
                    - last_evaluation
                ).total_seconds()
            )

        last_evaluation = snapshot.evaluation_time
        last_generation = snapshot.generation

        statuses = Counter(
            result.status
            for result in snapshot.results
        )

        valid = statuses.get("valid", 0)
        other = len(snapshot.results) - valid

        rss = current_rss_mib()

        memory_samples.append(rss)

        print(
            f"{snapshot.generation:4d} "
            f"{time.monotonic() - started:9.2f}s "
            f"{duration_ms:10.2f} "
            f"{rss:10.2f} "
            f"{valid:7d} "
            f"{other:7d} "
            f"{len(snapshot.results):8d}",
            flush=True,
        )

        assert len(snapshot.results) == 39

    try:

        service.start()

        deadline = started + args.duration

        while time.monotonic() < deadline:

            observe_snapshot()

            memory_samples.append(
                current_rss_mib()
            )

            remaining = deadline - time.monotonic()

            if remaining > 0:

                time.sleep(
                    min(
                        0.2,
                        args.interval / 10,
                        remaining,
                    )
                )

    except KeyboardInterrupt:

        print("\nBenchmark interrupted by operator")

    finally:

        print("\nStopping analytical service...")

        if not service.stop(timeout_seconds=10):

            raise RuntimeError(
                "Analytical worker did not stop "
                "within the expected period"
            )

    observe_snapshot()

    elapsed = time.monotonic() - started
    cpu_elapsed = time.process_time() - cpu_started

    final_rss = current_rss_mib()

    memory_samples.append(final_rss)

    state = service.get_state()

    print("\nExecution statistics")
    print("-" * 65)

    print_statistics(
        "Analytical execution",
        durations,
        "ms",
    )

    print_statistics(
        "Actual refresh interval",
        refresh_intervals,
        "seconds",
    )

    print("\nResource consumption")
    print("-" * 65)

    print(f"Wall-clock duration:  {elapsed:.3f} seconds")
    print(f"Process CPU time:     {cpu_elapsed:.3f} seconds")

    print(
        f"Mean CPU utilization: "
        f"{cpu_elapsed / elapsed * 100:.3f}% "
        f"of one logical CPU"
    )

    print(f"Initial RSS:          {initial_rss:.2f} MiB")
    print(f"Final RSS:            {final_rss:.2f} MiB")

    print(
        f"RSS change:           "
        f"{final_rss - initial_rss:+.2f} MiB"
    )

    print(
        f"Maximum sampled RSS:  "
        f"{max(memory_samples):.2f} MiB"
    )

    print(f"Peak process RSS:     {peak_rss_mib():.2f} MiB")

    print("\nOperational state")
    print("-" * 65)

    print(f"Attempts:             {state.attempt_count}")
    print(f"Successes:            {state.success_count}")
    print(f"Failures:             {state.failure_count}")
    print(f"Consecutive failures: {state.consecutive_failures}")
    print(f"Last error:           {state.last_error}")
    print(f"Running:              {state.running}")
    print(f"Refresh in progress:  {state.refresh_in_progress}")

    assert not state.running
    assert not state.refresh_in_progress

    assert state.attempt_count == (
        state.success_count + state.failure_count
    )

    assert state.success_count > 0
    assert state.failure_count == 0

    assert cache.get().generation == state.success_count

    assert len(durations) == state.success_count

    print("\nPASS: Operational consistency and orderly shutdown")


if __name__ == "__main__":
    main()
