/**
 * Picard Weather - Measurement Formatting
 *
 * Role
 * ----
 * Provide consistent presentation formatting for
 * environmental measurement values and timestamps.
 *
 * Responsibilities
 * ----------------
 * - Translate measurement identifiers into display labels.
 * - Apply measurement-specific numeric precision.
 * - Convert measurement units for presentation.
 * - Provide separately formatted values and units.
 * - Preserve the combined measurement formatting interface.
 * - Format elapsed time relative to observation timestamps.
 *
 * Scope Boundaries
 * ----------------
 * This module does not perform environmental analytics,
 * determine measurement validity, retrieve information
 * or construct DOM elements.
 *
 * Requirements
 * ------------
 * - Preserve existing measurement formatting semantics.
 * - Apply consistent formatting to latest measurements
 *   and backend-generated analytical values.
 * - Preserve valid zero and boolean values.
 * - Handle unavailable values explicitly.
 * - Avoid modifying source measurement objects.
 *
 * Semantics
 * ---------
 * Unit conversion is a presentation operation and does
 * not modify the underlying measurement.
 *
 * Measurement values and display units may be consumed
 * separately or combined into a single formatted string.
 *
 * Observation age is relative to the current browser clock
 * and must be recalculated to remain current.
 *
 * Design Decisions
 * ----------------
 * Structured formatted values allow presentation components
 * to independently style numeric values and display units.
 *
 * The existing formatValue interface delegates to the
 * structured formatter to avoid duplicated formatting rules.
 *
 * POC Limitations
 * ---------------
 * Display precision and preferred units are statically defined.
 *
 * Localization is limited to existing browser timestamp
 * presentation behavior.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce configurable display
 * units, locale-aware formatting and shared measurement
 * presentation metadata.
 */

import type { Measurement } from "./models";


const LABELS: Readonly<Record<string, string>> = {

    temperature: "Temperature",
    humidity: "Relative humidity",
    wind_speed: "Wind speed",
    wind_direction: "Wind direction",
    rain_counter: "Rain counter",
    rainfall_today: "Rainfall Today",
    battery_ok: "Battery"
};


const COMPASS_DIRECTIONS = [

    "N", "NNE", "NE", "ENE",
    "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW",
    "W", "WNW", "NW", "NNW"
];


export type FormattableMeasurement = Pick<
    Measurement,
    "measurement_id" | "value" | "unit"
>;


export interface FormattedMeasurement {

    readonly value: string;
    readonly unit: string;
}


/**
 * Translate a measurement identifier into a display label.
 */

export function formatLabel(
    measurementId: string
): string {

    const knownLabel = Object.hasOwn(
        LABELS,
        measurementId
    )
        ? LABELS[measurementId]
        : undefined;

    if (knownLabel !== undefined) {

        return knownLabel;
    }

    const label = measurementId.replace(/_/g, " ");

    return label.charAt(0).toUpperCase()
        + label.slice(1);
}


/**
 * Format elapsed time relative to a source timestamp.
 *
 * Invalid and future timestamps must not be represented
 * as valid elapsed observation times.
 */

export function formatObservationAge(
    timestamp: string | null
): string {

    if (timestamp === null) {

        return "—";
    }

    const observedAt = Date.parse(timestamp);

    if (!Number.isFinite(observedAt)) {

        return "Invalid timestamp";
    }

    const age = Math.floor(
        (Date.now() - observedAt) / 1000
    );

    if (age < 0) {

        return "Clock discrepancy";
    }

    if (age === 0) {

        return "Just now";
    }

    if (age < 60) {

        return `${age}s ago`;
    }

    const minutes = Math.floor(age / 60);
    const seconds = age % 60;

    if (minutes < 60) {

        return `${minutes}m ${seconds}s ago`;
    }

    const hours = Math.floor(minutes / 60);

    if (hours < 24) {

        return `${hours}h ${minutes % 60}m ago`;
    }

    const days = Math.floor(hours / 24);

    return `${days}d ${hours % 24}h ago`;
}


/**
 * Format a measurement into separate display value
 * and display unit components.
 *
 * This function accepts both latest measurements and
 * analytical result values through a common structural
 * input contract.
 */

export function formatMeasurement(
    measurement: FormattableMeasurement
): FormattedMeasurement {

    const {
        measurement_id,
        value,
        unit
    } = measurement;

    if (value === null) {

        return {
            value: "Unavailable",
            unit: ""
        };
    }

    if (typeof value === "boolean") {

        if (measurement_id === "battery_ok") {

            return {
                value: value ? "OK" : "Low",
                unit: ""
            };
        }

        return {
            value: value ? "Yes" : "No",
            unit: ""
        };
    }

    if (typeof value === "number") {

        if (!Number.isFinite(value)) {

            return {
                value: "Invalid",
                unit: ""
            };
        }

        switch (measurement_id) {

            case "temperature":

                return {
                    value: value.toFixed(1),
                    unit: `°${unit}`
                };

            case "humidity":

                return {
                    value: value.toFixed(0),
                    unit
                };

            case "wind_speed":

                if (unit === "km/h") {

                    return {
                        value:
                            (value / 1.609344).toFixed(1),
                        unit: "mph"
                    };
                }

                break;

            case "wind_direction":

                if (unit === "deg") {

                    const normalized =
                        ((value % 360) + 360) % 360;

                    const direction =
                        COMPASS_DIRECTIONS[
                            Math.round(normalized / 22.5)
                            % 16
                        ];

                    return {
                        value:
                            `${direction} `
                            + `(${value.toFixed(1)}°)`,
                        unit: ""
                    };
                }

                break;

            case "rain_counter":
            case "rainfall_today":

                return {
                    value: value.toFixed(2),
                    unit
                };
        }
    }

    return {
        value: String(value),
        unit
    };
}


/**
 * Combine formatted measurement components.
 *
 * Retains the existing single-string formatting interface.
 */

export function formatValue(
    measurement: FormattableMeasurement
): string {

    const formatted = formatMeasurement(measurement);

    return formatted.unit
        ? `${formatted.value} ${formatted.unit}`
        : formatted.value;
}
