/**
 * Picard Weather - Extrema Presentation Formatting
 *
 * Role
 * ----
 * Translate backend-generated observed minimum and
 * maximum results into compact presentation information.
 *
 * Responsibilities
 * ----------------
 * - Resolve individual analytical result statuses.
 * - Format valid extrema using shared measurement rules.
 * - Combine independently available extrema into ranges.
 * - Preserve detailed analytical status descriptions.
 * - Provide observation metadata for presentation tooltips.
 *
 * Scope Boundaries
 * ----------------
 * This module does not calculate extrema, retrieve
 * observations, select reporting windows, assess snapshot
 * freshness or construct DOM elements.
 *
 * Requirements
 * ------------
 * - Preserve valid zero-valued extrema.
 * - Respect backend analytical statuses.
 * - Support independent minimum and maximum availability.
 * - Never substitute current measurements for missing extrema.
 * - Avoid combining incompatible display units.
 * - Preserve the distinction between missing, insufficient,
 *   stale, invalid and non-applicable results.
 *
 * Semantics
 * ---------
 * Extrema describe received observations within the
 * backend-defined analytical reporting window.
 *
 * Analytical status takes precedence over result value.
 *
 * A missing result represents unavailable information.
 *
 * A valid result must contain a finite numeric value.
 *
 * An unavailable endpoint is represented by an em dash
 * when the other endpoint remains available.
 *
 * Shared display units appear once for a complete range.
 *
 * Design Decisions
 * ----------------
 * Structured presentation objects separate formatting
 * from DOM construction.
 *
 * Existing measurement formatters provide unit conversion
 * and numeric precision.
 *
 * Detailed result metadata is exposed through descriptive
 * tooltip text.
 *
 * POC Limitations
 * ---------------
 * The range presentation is specifically labeled for the
 * configured rolling 24-hour extrema.
 *
 * Detailed metadata uses plain-text tooltip descriptions.
 *
 * Snapshot-level freshness is handled independently.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce configurable reporting
 * windows, localized range formatting and dedicated
 * analytical detail views.
 */

import type {
    AnalyticalResult
} from "./analysis-models";

import type {
    ExtremaResults
} from "./analysis-presentation";

import {
    formatMeasurement
} from "./formatters";


export type ExtremaDisplayStatus =
    | "valid"
    | "unavailable"
    | "insufficient_data"
    | "stale_data"
    | "invalid_data"
    | "not_applicable";


export interface FormattedExtremum {

    readonly status: ExtremaDisplayStatus;
    readonly value: string | null;
    readonly unit: string;
    readonly description: string;
}


export interface FormattedExtrema {

    readonly text: string;
    readonly description: string;

    readonly minimum: FormattedExtremum;
    readonly maximum: FormattedExtremum;
}


const STATUS_LABELS:
    Record<ExtremaDisplayStatus, string> = {

    valid: "Available",
    unavailable: "Unavailable",
    insufficient_data: "Insufficient data",
    stale_data: "Stale data",
    invalid_data: "Invalid data",
    not_applicable: "Not applicable"
};


/**
 * Construct a presentation object for an unavailable
 * or otherwise unusable analytical result.
 */

function unavailableExtremum(
    status: Exclude<ExtremaDisplayStatus, "valid">,
    label: string
): FormattedExtremum {

    return {
        status,
        value: null,
        unit: "",
        description: `${label}: ${STATUS_LABELS[status]}`
    };
}


/**
 * Resolve and format an individual extrema result.
 *
 * The expected analysis identifier prevents an unrelated
 * analytical result from being presented as an extremum.
 */

export function formatExtremum(
    result: Readonly<AnalyticalResult> | undefined,
    expectedAnalysis: "minimum" | "maximum"
): FormattedExtremum {

    const label = expectedAnalysis === "minimum"
        ? "Minimum"
        : "Maximum";

    if (result === undefined) {

        return unavailableExtremum(
            "unavailable",
            label
        );
    }

    if (result.analysis_id !== expectedAnalysis) {

        return unavailableExtremum(
            "invalid_data",
            label
        );
    }

    switch (result.status) {

        case "insufficient_data":
        case "stale_data":
        case "invalid_data":
        case "not_applicable":

            return unavailableExtremum(
                result.status,
                label
            );

        case "valid":

            break;

        default:

            return unavailableExtremum(
                "invalid_data",
                label
            );
    }

    if (
        typeof result.value !== "number"
        || !Number.isFinite(result.value)
    ) {

        return unavailableExtremum(
            "invalid_data",
            label
        );
    }

    const formatted = formatMeasurement(result);

    const displayValue = formatted.unit
        ? `${formatted.value} ${formatted.unit}`
        : formatted.value;

    const description = [
        `${label}: ${displayValue}`,
        `Observations evaluated: ${result.observation_count}`
    ];

    if (result.result_observed_at !== null) {

        description.push(
            "Observed: "
            + new Date(
                result.result_observed_at
            ).toLocaleString()
        );
    }

    return {
        status: "valid",
        value: formatted.value,
        unit: formatted.unit,
        description: description.join("\n")
    };
}


/**
 * Combine independently resolved extrema into a compact
 * rolling 24-hour range presentation.
 *
 * Null indicates that both analytical results explicitly
 * report non-applicability.
 *
 * Measurement-level presentation applicability remains
 * the responsibility of the caller.
 */

export function formatExtrema(
    results: ExtremaResults
): FormattedExtrema | null {

    const minimum = formatExtremum(
        results.minimum,
        "minimum"
    );

    const maximum = formatExtremum(
        results.maximum,
        "maximum"
    );

    if (
        minimum.status === "not_applicable"
        && maximum.status === "not_applicable"
    ) {

        return null;
    }

    let range: string;

    if (
        minimum.value !== null
        && maximum.value !== null
    ) {

        if (minimum.unit === maximum.unit) {

            range =
                `${minimum.value} – ${maximum.value}`
                + (maximum.unit
                    ? ` ${maximum.unit}`
                    : "");

        } else {

            // Do not imply that incompatible display
            // units constitute a meaningful range.

            range = "Invalid range";
        }

    } else if (minimum.value !== null) {

        range = minimum.value
            + (minimum.unit
                ? ` ${minimum.unit}`
                : "")
            + " – —";

    } else if (maximum.value !== null) {

        range = "— – "
            + maximum.value
            + (maximum.unit
                ? ` ${maximum.unit}`
                : "");

    } else if (minimum.status === maximum.status) {

        range = STATUS_LABELS[minimum.status];

    } else {

        range = "Unavailable";
    }

    return {
        text: `24h: ${range}`,

        description: [
            "Rolling 24-hour observed extrema",
            minimum.description,
            maximum.description
        ].join("\n\n"),

        minimum,
        maximum
    };
}
