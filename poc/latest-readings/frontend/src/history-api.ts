/**
 * Picard Weather - Historical Data API Client
 *
 * Role
 * ----
 * Retrieve and validate historical weather snapshots.
 *
 * Responsibilities
 * ----------------
 * - Submit on-demand historical retrieval requests.
 * - Verify the supported schema version.
 * - Verify temporal and structural consistency.
 * - Support caller-controlled cancellation.
 * - Propagate retrieval and validation failures.
 *
 * Scope Boundaries
 * ----------------
 * This module does not schedule retrieval, retain
 * historical snapshots, perform aggregation or render
 * historical data.
 *
 * Requirements
 * ------------
 * - Use same-origin API requests.
 * - Disable browser HTTP caching.
 * - Reject inconsistent temporal boundaries.
 * - Reject inconsistent interval cardinality.
 * - Reject duplicate series identities.
 * - Reject inconsistent interval values and counts.
 *
 * Design Decisions
 * ----------------
 * Historical retrieval is intentionally independent
 * of the periodic dashboard polling infrastructure.
 *
 * Runtime validation occurs before a response is
 * accepted by the presentation layer.
 */

import type {
    HistoricalReadings
} from "./history-models";

const SUPPORTED_SCHEMA_VERSION = "1.0";

const DEFAULT_LOOKBACK_MINUTES = 480;

const MAX_LOOKBACK_MINUTES = 480;


function isRecord(
    value: unknown
): value is Record<string, unknown> {

    return typeof value === "object"
        && value !== null
        && !Array.isArray(value);
}


function isPositiveInteger(
    value: unknown
): value is number {

    return typeof value === "number"
        && Number.isSafeInteger(value)
        && value > 0;
}


function invalidResponse(reason: string): never {

    throw new Error(
        `Invalid historical response: ${reason}`
    );
}


/**
 * Validate an API response before exposing it
 * as a historical snapshot.
 */

export function validateHistoricalReadings(
    data: unknown
): HistoricalReadings {

    if (!isRecord(data)) {

        invalidResponse("Expected an object");
    }

    if (data.schema_version !== SUPPORTED_SCHEMA_VERSION) {

        invalidResponse("Unsupported schema version");
    }

    if (
        typeof data.window_start !== "string"
        || typeof data.window_end !== "string"
    ) {

        invalidResponse("Missing temporal boundaries");
    }

    const start = Date.parse(data.window_start);
    const end = Date.parse(data.window_end);

    if (
        !Number.isFinite(start)
        || !Number.isFinite(end)
        || end <= start
    ) {

        invalidResponse("Invalid temporal boundaries");
    }

    if (!isPositiveInteger(data.interval_seconds)) {

        invalidResponse("Invalid interval duration");
    }

    if (!isPositiveInteger(data.interval_count)) {

        invalidResponse("Invalid interval count");
    }

    const expectedDuration =
        data.interval_seconds
        * data.interval_count
        * 1000;

    if (end - start !== expectedDuration) {

        invalidResponse("Inconsistent window duration");
    }

    if (!Array.isArray(data.series)) {

        invalidResponse("Missing measurement series");
    }

    const identities = new Set<string>();

    for (const series of data.series) {

        if (!isRecord(series)) {

            invalidResponse("Invalid measurement series");
        }

        if (
            typeof series.sensor_id !== "string"
            || typeof series.sensor_name !== "string"
            || typeof series.measurement_id !== "string"
            || typeof series.unit !== "string"
        ) {

            invalidResponse("Invalid series metadata");
        }

        const identity = JSON.stringify([
            series.sensor_id,
            series.measurement_id
        ]);

        if (identities.has(identity)) {

            invalidResponse("Duplicate series identity");
        }

        identities.add(identity);

        if (
            !Array.isArray(series.intervals)
            || series.intervals.length !== data.interval_count
        ) {

            invalidResponse("Inconsistent series cardinality");
        }

        for (const interval of series.intervals) {

            if (!isRecord(interval)) {

                invalidResponse("Invalid interval");
            }

            const { value, count } = interval;

            if (
                typeof count !== "number"
                || !Number.isSafeInteger(count)
                || count < 0
            ) {

                invalidResponse("Invalid sample count");
            }

            if (count === 0) {

                if (value !== null) {

                    invalidResponse(
                        "Empty interval contains a value"
                    );
                }

            } else {

                if (
                    typeof value !== "number"
                    || !Number.isFinite(value)
                ) {

                    invalidResponse(
                        "Populated interval lacks a valid value"
                    );
                }
            }
        }
    }

    return data as unknown as HistoricalReadings;
}


/**
 * Retrieve a new historical snapshot.
 *
 * The caller determines when retrieval occurs and
 * how the returned snapshot is retained.
 */

export async function getHistoricalReadings(
    lookbackMinutes = DEFAULT_LOOKBACK_MINUTES,
    signal?: AbortSignal
): Promise<HistoricalReadings> {

    if (
        !isPositiveInteger(lookbackMinutes)
        || lookbackMinutes > MAX_LOOKBACK_MINUTES
    ) {

        throw new Error("Unsupported lookback duration");
    }

    const query = new URLSearchParams({
        lookback_minutes: String(lookbackMinutes)
    });

    const response = await fetch(
        `/api/weather/history?${query}`,
        {
            cache: "no-store",
            signal
        }
    );

    if (!response.ok) {

        throw new Error(
            `Historical API request failed: ${response.status}`
        );
    }

    const data: unknown = await response.json();

    return validateHistoricalReadings(data);
}