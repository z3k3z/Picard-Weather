/**
 * Picard Weather - Frontend Analytical Contracts
 *
 * Role
 * ----
 * Define frontend representations of the public analytical
 * and operational API response contracts.
 *
 * Responsibilities
 * ----------------
 * - Represent analytical snapshot metadata.
 * - Represent sensor-oriented analytical result collections.
 * - Preserve analytical values and availability statuses.
 * - Represent analytical reporting windows.
 * - Represent backend-generated trend classifications.
 * - Represent analytical service operational information.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve analytical snapshots,
 * execute analytical algorithms, manage application state,
 * perform runtime validation or render analytical results.
 *
 * Requirements
 * ------------
 * - Remain consistent with backend API schema version 1.0.
 * - Preserve generic analytical value types.
 * - Distinguish unavailable values from zero.
 * - Support multiple reporting windows per operation.
 * - Distinguish trend classification from result availability.
 * - Preserve analytical and operational temporal metadata.
 *
 * Semantics
 * ---------
 * Analytical timestamps are represented as ISO 8601 strings.
 *
 * An analytical snapshot represents the latest successfully
 * completed backend analytical workload.
 *
 * Snapshot generation identifiers are local to the backend
 * application process lifetime.
 *
 * Individual analytical results may be unavailable.
 *
 * Analytical windows are start-inclusive and end-exclusive.
 *
 * Trend classifications represent backend-calculated values,
 * not frontend-derived classifications.
 *
 * Design Decisions
 * ----------------
 * Analytical and latest-reading contracts remain separate.
 *
 * The existing generic MeasurementValue type is reused.
 *
 * Trend classifications and analytical availability statuses
 * are represented independently.
 *
 * Measurement and analysis identifiers remain extensible
 * strings rather than closed enumerations.
 *
 * POC Limitations
 * ---------------
 * TypeScript interfaces provide compile-time contracts but
 * do not independently validate received JSON payloads.
 *
 * No automated backend-to-frontend schema generation is
 * implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering should consider generated API contracts,
 * runtime schema validation and compatibility management.
 *
 * Future analytical contracts may include provenance,
 * resolution, coverage and data quality information.
 */

import type { MeasurementValue } from "./models";

export type AnalyticalValue = MeasurementValue;

export type AnalyticalStatus =
    | "valid"
    | "insufficient_data"
    | "stale_data"
    | "not_applicable"
    | "invalid_data";

export type Trend =
    | "stable"
    | "plateauing_up"
    | "plateauing_down"
    | "transitioning_up"
    | "transitioning_down"
    | "variable";

export interface AnalyticalResult {

    measurement_id: string;
    analysis_id: string;

    value: AnalyticalValue;
    unit: string;
    status: AnalyticalStatus;

    window_seconds: number;
    window_start: string;
    window_end: string;

    calculated_at: string;

    observation_count: number;

    first_observed_at: string | null;
    last_observed_at: string | null;
    result_observed_at: string | null;
}

export interface SensorAnalyses {

    sensor_id: string;
    sensor_name: string;

    analyses: AnalyticalResult[];
}

export interface AnalysisResponse {

    schema_version: "1.0";

    generation: number;

    evaluation_time: string;
    generated_at: string;

    sensors: SensorAnalyses[];
}

export interface AnalysisStatusResponse {

    schema_version: "1.0";

    running: boolean;
    refresh_in_progress: boolean;

    refresh_interval_seconds: number;

    attempt_count: number;
    success_count: number;
    failure_count: number;
    consecutive_failures: number;

    last_attempt_at: string | null;
    last_success_at: string | null;
    last_failure_at: string | null;

    current_generation: number | null;

    current_evaluation_time: string | null;
    current_generated_at: string | null;

    last_execution_duration_seconds: number | null;
}
