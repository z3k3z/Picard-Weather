/**
 * Picard Weather - Analytical API Client
 *
 * Role
 * ----
 * Retrieve backend-generated analytical snapshots
 * through the public weather API.
 *
 * Responsibilities
 * ----------------
 * - Retrieve the latest analytical snapshot.
 * - Verify supported API schema versions.
 * - Distinguish snapshot unavailability from other
 *   HTTP request failures.
 * - Support caller-controlled request cancellation.
 *
 * Scope Boundaries
 * ----------------
 * This module does not schedule requests, retain
 * previous snapshots, assess analytical freshness,
 * execute analytical algorithms or render results.
 *
 * Requirements
 * ------------
 * - Consume the public analytical API contract.
 * - Disable browser HTTP caching.
 * - Reject unsupported API schema versions.
 * - Communicate expected snapshot unavailability.
 * - Propagate unexpected retrieval failures.
 * - Preserve received analytical result information.
 *
 * Semantics
 * ---------
 * HTTP 200 represents successful retrieval of a
 * published analytical snapshot.
 *
 * Individual analytical results may be unavailable
 * within a successfully retrieved snapshot.
 *
 * HTTP 503 represents temporary snapshot
 * unavailability.
 *
 * Successful retrieval does not establish that the
 * analytical snapshot is temporally fresh.
 *
 * Cancellation is controlled by the caller through
 * an optional AbortSignal.
 *
 * Design Decisions
 * ----------------
 * Analytical retrieval remains independent of the
 * latest-readings API client.
 *
 * A dedicated error type distinguishes expected
 * snapshot unavailability from other failures.
 *
 * Relative endpoint paths preserve same-origin
 * operation through development and deployed servers.
 *
 * No automatic retries are performed by this module.
 *
 * POC Limitations
 * ---------------
 * Response validation is limited to schema version
 * verification and basic snapshot structure checks.
 *
 * Comprehensive runtime validation of individual
 * analytical results is not implemented.
 *
 * No conditional HTTP requests are implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering should consider generated
 * API clients, runtime schema validation, standardized
 * request timeouts and common transport infrastructure.
 *
 * Future implementations may support conditional
 * requests to avoid retransmitting unchanged snapshots.
 */

import type { AnalysisResponse } from "./analysis-models";


const ANALYSIS_ENDPOINT = "/api/weather/analysis";

const SUPPORTED_SCHEMA_VERSION = "1.0";


export class AnalysisUnavailableError extends Error {

    constructor() {

        super("Analytical snapshot unavailable");

        this.name = "AnalysisUnavailableError";
    }
}


export async function getAnalysis(
    signal?: AbortSignal
): Promise<AnalysisResponse> {

    const response = await fetch(
        ANALYSIS_ENDPOINT,
        {
            cache: "no-store",
            signal
        }
    );

    // Snapshot unavailability is expected during
    // backend startup or before a successful refresh.

    if (response.status === 503) {

        throw new AnalysisUnavailableError();
    }

    if (!response.ok) {

        throw new Error(
            `Analytical API request failed: ${response.status}`
        );
    }

    const data = await response.json();

    if (
        data?.schema_version
        !== SUPPORTED_SCHEMA_VERSION
    ) {

        throw new Error(
            `Unsupported analytical schema version: `
            + `${data?.schema_version}`
        );
    }

    // Reject obviously malformed snapshots before
    // transferring them to application state.

    if (
        !Number.isInteger(data.generation)
        || data.generation < 1
        || typeof data.evaluation_time !== "string"
        || typeof data.generated_at !== "string"
        || !Number.isFinite(
            Date.parse(data.evaluation_time)
        )
        || !Number.isFinite(
            Date.parse(data.generated_at)
        )
        || !Array.isArray(data.sensors)
    ) {

        throw new Error(
            "Invalid analytical snapshot structure"
        );
    }

    return data as AnalysisResponse;
}
