/**
 * Picard Weather - Analytical Result Index
 *
 * Role
 * ----
 * Provide efficient lookup of backend-generated analytical
 * results within an analytical snapshot.
 *
 * Responsibilities
 * ----------------
 * - Index analytical results by semantic identity.
 * - Support multiple analytical reporting windows.
 * - Detect duplicate analytical result identities.
 * - Provide direct access to individual results.
 * - Provide access to results associated with a sensor.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve analytical snapshots,
 * execute analytical algorithms, schedule refreshes,
 * assess freshness or render analytical information.
 *
 * Requirements
 * ------------
 * - Preserve all indexed analytical results.
 * - Distinguish missing results from unavailable results.
 * - Support extensible measurement and analysis identifiers.
 * - Prevent ambiguous result lookup.
 * - Avoid modifying the source analytical snapshot.
 *
 * Semantics
 * ---------
 * An analytical result identity consists of:
 *
 *   sensor_id
 *   measurement_id
 *   analysis_id
 *   window_seconds
 *
 * Absolute window boundaries are excluded from lookup
 * identity because they change across snapshot generations.
 *
 * A missing result is represented by undefined.
 *
 * An unavailable result remains accessible with its
 * original null value and analytical status.
 *
 * Design Decisions
 * ----------------
 * A Map provides direct lookup by analytical identity.
 *
 * Composite keys use JSON serialization of identity
 * components to avoid delimiter-related key collisions.
 *
 * A secondary sensor index supports sensor-oriented
 * diagnostic presentation.
 *
 * Duplicate result identities are rejected rather than
 * silently replacing an existing result.
 *
 * A new index is constructed for each accepted snapshot.
 *
 * POC Limitations
 * ---------------
 * Indexed results reference the original response objects.
 *
 * Consumers must treat analytical snapshots and indexed
 * results as read-only.
 *
 * Comprehensive runtime schema validation is not performed.
 *
 * Migration Considerations
 * ------------------------
 * Future analytical identity may incorporate resolution,
 * algorithm version or analytical configuration identity.
 *
 * Formal frontend engineering may introduce immutable
 * application state and generated API contracts.
 */

import type {
    AnalysisResponse,
    AnalyticalResult
} from "./analysis-models";


function resultKey(
    sensorId: string,
    measurementId: string,
    analysisId: string,
    windowSeconds: number
): string {

    return JSON.stringify([
        sensorId,
        measurementId,
        analysisId,
        windowSeconds
    ]);
}


export class AnalysisIndex {

    private readonly results =
        new Map<string, AnalyticalResult>();

    private readonly sensorResults =
        new Map<string, AnalyticalResult[]>();

    constructor(snapshot: AnalysisResponse) {

        for (const sensor of snapshot.sensors) {

            for (const result of sensor.analyses) {

                const key = resultKey(
                    sensor.sensor_id,
                    result.measurement_id,
                    result.analysis_id,
                    result.window_seconds
                );

                if (this.results.has(key)) {

                    throw new Error(
                        `Duplicate analytical result: ${key}`
                    );
                }

                this.results.set(key, result);

                let grouped = this.sensorResults.get(
                    sensor.sensor_id
                );

                if (grouped === undefined) {

                    grouped = [];

                    this.sensorResults.set(
                        sensor.sensor_id,
                        grouped
                    );
                }

                grouped.push(result);
            }
        }
    }

    /**
     * Retrieve an analytical result by its semantic identity.
     *
     * Undefined indicates that the requested result is absent
     * from the indexed snapshot.
     */

    get(
        sensorId: string,
        measurementId: string,
        analysisId: string,
        windowSeconds: number
    ): Readonly<AnalyticalResult> | undefined {

        return this.results.get(
            resultKey(
                sensorId,
                measurementId,
                analysisId,
                windowSeconds
            )
        );
    }

    /**
     * Retrieve all indexed analytical results for a sensor.
     *
     * Results retain their original relative ordering.
     */

    getSensorResults(
        sensorId: string
    ): ReadonlyArray<Readonly<AnalyticalResult>> {

        return this.sensorResults.get(sensorId) ?? [];
    }

    /**
     * Return the total number of indexed analytical results.
     */

    get size(): number {

        return this.results.size;
    }
}
