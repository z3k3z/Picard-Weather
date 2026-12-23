/**
 * Picard Weather - Historical Data Models
 *
 * Role
 * ----
 * Define the frontend representation of the historical
 * weather API contract.
 *
 * Requirements
 * ------------
 * - Support multiple sensors and measurement series.
 * - Represent a common temporal domain.
 * - Preserve interval values and sample counts.
 * - Explicitly represent missing observations.
 *
 * Semantics
 * ---------
 * Each interval represents a half-open temporal range:
 * [start, end).
 *
 * Interval boundaries are derived from the common window
 * start, interval duration and zero-based interval index.
 *
 * A populated interval contains the arithmetic mean of
 * its contributing observations.
 *
 * An empty interval has a null value and a zero count.
 *
 * A numeric value of zero is a valid measurement and
 * does not represent missing information.
 *
 * All series share identical temporal boundaries.
 *
 * Constraints
 * -----------
 * The frontend does not reconstruct missing values,
 * interpolate measurements or repeat backend aggregation.
 *
 * Migration Considerations
 * ------------------------
 * The interval model is independent of the current
 * one-minute resolution and eight-hour lookback policy.
 */

export interface HistoricalInterval {
    readonly value: number | null;
    readonly count: number;
}

export interface HistoricalSeries {
    readonly sensor_id: string;
    readonly sensor_name: string;
    readonly measurement_id: string;
    readonly unit: string;
    readonly intervals: readonly HistoricalInterval[];
}

export interface HistoricalReadings {
    readonly schema_version: "1.0";
    readonly window_start: string;
    readonly window_end: string;
    readonly interval_seconds: number;
    readonly interval_count: number;
    readonly series: readonly HistoricalSeries[];
}