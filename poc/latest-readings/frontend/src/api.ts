/**
 * Picard Weather - Latest Readings API Client
 *
 * Role
 * ----
 * Retrieve the latest environmental measurements
 * through the public weather API.
 *
 * Responsibilities
 * ----------------
 * - Retrieve latest sensor readings.
 * - Verify supported API schema versions.
 * - Propagate retrieval failures.
 * - Support caller-controlled request cancellation.
 *
 * Scope Boundaries
 * ----------------
 * This module does not schedule requests, retain
 * previous readings, assess observation freshness
 * or render measurement information.
 *
 * Semantics
 * ---------
 * Successful retrieval does not imply that individual
 * sensor observations are current or available.
 *
 * Cancellation is controlled by the caller through
 * an optional AbortSignal.
 *
 * Design Decisions
 * ----------------
 * Relative endpoint paths support same-origin operation.
 *
 * Browser HTTP caching is disabled.
 *
 * Optional cancellation preserves compatibility with
 * existing callers while supporting common polling
 * infrastructure.
 *
 * POC Limitations
 * ---------------
 * Runtime response validation is limited to schema
 * version verification.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering should consider generated API
 * clients, runtime schema validation and common
 * request transport infrastructure.
 */

import type { LatestReadings } from "./models";

const SUPPORTED_SCHEMA_VERSION = "1.0";

export async function getLatestReadings(
    signal?: AbortSignal
): Promise<LatestReadings> {

    const response = await fetch(
        "/api/weather/latest",
        {
            cache: "no-store",
            signal
        }
    );

    if (!response.ok) {

        throw new Error(
            `API request failed: ${response.status}`
        );
    }

    const data = await response.json();

    if (data?.schema_version !== SUPPORTED_SCHEMA_VERSION) {

        throw new Error(
            `Unsupported schema version: ${data?.schema_version}`
        );
    }

    return data as LatestReadings;
}
