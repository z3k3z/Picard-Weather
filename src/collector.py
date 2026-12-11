"""Continuous raw weather message acquisition."""

import argparse
import logging
import signal
import subprocess
from datetime import datetime, timezone
from pathlib import Path


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)

logger = logging.getLogger("weather-acquisition")


def collect(output_dir, frequency, protocol):
    output_dir.mkdir(parents=True, exist_ok=True)

    command = [
        "rtl_433",
        "-f", frequency,
        "-R", str(protocol),
        "-M", "level",
        "-M", "time:utc",
        "-M", "time:iso",
        "-F", "json",
    ]

    logger.info("Starting acquisition: %s", " ".join(command))

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    stopping = False
    output_file = None
    active_date = None

    def shutdown(signum, frame):
        nonlocal stopping
        stopping = True
        if process.poll() is None:
            process.terminate()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        for line in process.stdout:
            if not line.strip():
                continue

            current_date = datetime.now(timezone.utc).date()

            if current_date != active_date:
                if output_file is not None:
                    output_file.close()

                path = output_dir / f"{current_date.isoformat()}.jsonl"

                output_file = path.open(
                    "a",
                    encoding="utf-8",
                    buffering=1,
                )

                active_date = current_date
                logger.info("Writing raw data to %s", path)

            output_file.write(line)
            output_file.flush()

        return_code = process.wait()

        if not stopping:
            logger.error(
                "Decoder exited unexpectedly: %s",
                return_code,
            )
            return 1

        return 0

    finally:
        if process.poll() is None:
            process.terminate()

            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        if output_file is not None:
            output_file.close()

        process.stdout.close()
        logger.info("Acquisition stopped")


def main():
    parser = argparse.ArgumentParser(
        description="Collect raw decoded weather messages."
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--frequency",
        default="433.92M",
    )

    parser.add_argument(
        "--protocol",
        type=int,
        default=40,
    )

    args = parser.parse_args()

    return collect(
        args.output_dir,
        args.frequency,
        args.protocol,
    )


if __name__ == "__main__":
    raise SystemExit(main())
