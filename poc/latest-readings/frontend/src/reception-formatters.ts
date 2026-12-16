/**
 * Picard Weather - Reception Statistics Formatting
 *
 * Role
 * ----
 * Translate backend-generated sensor reception statistics
 * into consistent presentation-ready information.
 *
 * Responsibilities
 * ----------------
 * - Resolve analytical result availability and validity.
 * - Format reception counts, percentages and intervals.
 * - Preserve backend analytical result semantics.
 * - Provide bounded graphical reliability representations.
 * - Expose analytical metadata for presentation details.
 *
 * Scope Boundaries
 * ----------------
 * This module does not calculate reception reliability,
 * estimate expected transmissions, identify reception
 * gaps, retrieve observations, schedule requests or
 * construct DOM elements.
 *
 * Requirements
 * ------------
 * - Respect backend analytical statuses.
 * - Preserve valid zero-valued results.
 * - Preserve numerical reliability exceeding 100 percent.
 * - Reject invalid numeric values and analytical identities.
 * - Distinguish unavailable information from zero reception.
 * - Avoid modifying backend analytical results.
 *
 * Semantics
 * ---------
 * Reception reliability is the backend-calculated ratio
 * of received transmissions to expected transmissions,
 * expressed as a percentage.
 *
 * Reliability may exceed 100 percent because expected
 * transmissions are based on nominal transmission cadence.
 *
 * Graphical reliability representations are bounded to
 * the interval from zero through 100 percent. This bound
 * affects presentation only, not the reported value.
 *
 * Expected transmission counts may be fractional.
 *
 * Received transmission counts must be nonnegative
 * integers.
 *
 * Maximum reception gap represents the interval between
 * received transmissions, not necessarily the complete
 * duration of an acquisition outage.
 *
 * Analytical status takes precedence over result value.
 *
 * Design Decisions
 * ----------------
 * Presentation definitions are centralized by analytical
 * identifier.
 *
 * Numeric formatting uses the en-US locale for consistent
 * presentation of decimal values and grouped counts.
 *
 * Expected transmission intervals retain up to two
 * decimal places to preserve nominal cadence precision.
 *
 * Structured formatting results separate textual values
 * from graphical reliability representations.
 *
 * POC Limitations
 * ---------------
 * Reception quality thresholds are not defined.
 *
 * No interpretation of reception reliability as acceptable,
 * degraded or unacceptable is performed.
 *
 * Snapshot-level freshness is handled separately.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce configurable display
 * precision, locale-aware formatting, reception quality
 * policies and additional radio-frequency diagnostics.
 */

import type {
    AnalyticalResult
} from "./analysis-models";

import type {
    ReceptionAnalysisId
} from "./analysis-presentation";


export type ReceptionDisplayStatus =
    | "valid"
    | "unavailable"
    | "insufficient_data"
    | "stale_data"
    | "invalid_data"
    | "not_applicable";


interface ReceptionDefinition {

    readonly label: string;
    readonly minimumFractionDigits: number;
    readonly maximumFractionDigits: number;
    readonly suffix: string;
}


const DEFINITIONS:
    Record<ReceptionAnalysisId, ReceptionDefinition> = {

    expected_transmission_count: {

        label: "Expected transmissions",
        minimumFractionDigits: 0,
        maximumFractionDigits: 1,
        suffix: ""
    },

    received_transmission_count: {

        label: "Received transmissions",
        minimumFractionDigits: 0,
        maximumFractionDigits: 0,
        suffix: ""
    },

    reception_reliability: {

        label: "Reception reliability",
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
        suffix: "%"
    },

    mean_reception_interval: {

        label: "Mean reception interval",
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
        suffix: " s"
    },

    maximum_reception_gap: {

        label: "Maximum reception gap",
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
        suffix: " s"
    },

    expected_transmission_interval: {

        label: "Nominal transmission interval",
        minimumFractionDigits: 0,
        maximumFractionDigits: 2,
        suffix: " s"
    }
};


const STATUS_LABELS:
    Record<ReceptionDisplayStatus, string> = {

    valid: "Available",
    unavailable: "Unavailable",
    insufficient_data: "Insufficient data",
    stale_data: "Stale data",
    invalid_data: "Invalid data",
    not_applicable: "—"
};


export interface FormattedReception {

    readonly analysisId: ReceptionAnalysisId;

    readonly label: string;

    readonly status: ReceptionDisplayStatus;

    readonly text: string;

    readonly numericValue: number | null;

    readonly barPercentage: number | null;

    readonly description: string;
}


/**
 * Construct presentation information for an unavailable
 * or otherwise unusable reception result.
 */

function unavailableReception(
    analysisId: ReceptionAnalysisId,
    status: Exclude<ReceptionDisplayStatus, "valid">
): FormattedReception {

    const label = DEFINITIONS[analysisId].label;

    const text = STATUS_LABELS[status];

    return {

        analysisId,
        label,
        status,
        text,

        numericValue: null,

        barPercentage: null,

        description:
            `${label}: `
            + (status === "not_applicable"
                ? "Not applicable"
                : text)
    };
}


/**
 * Format a backend-generated reception statistic.
 *
 * Analytical status and identity must be valid before
 * numeric formatting is performed.
 *
 * The original numeric value is preserved separately
 * from the rounded textual presentation.
 */

export function formatReception(
    result: Readonly<AnalyticalResult> | undefined,
    analysisId: ReceptionAnalysisId
): FormattedReception {

    const definition = DEFINITIONS[analysisId];

    if (result === undefined) {

        return unavailableReception(
            analysisId,
            "unavailable"
        );
    }

    if (
        result.measurement_id !== "reception"
        || result.analysis_id !== analysisId
    ) {

        return unavailableReception(
            analysisId,
            "invalid_data"
        );
    }

    switch (result.status) {

        case "insufficient_data":
        case "stale_data":
        case "invalid_data":
        case "not_applicable":

            return unavailableReception(
                analysisId,
                result.status
            );

        case "valid":

            break;

        default:

            return unavailableReception(
                analysisId,
                "invalid_data"
            );
    }

    const value = result.value;

    if (
        typeof value !== "number"
        || !Number.isFinite(value)
        || value < 0
    ) {

        return unavailableReception(
            analysisId,
            "invalid_data"
        );
    }

    // Received transmission counts represent discrete
    // reception events and must not be fractional.

    if (
        analysisId === "received_transmission_count"
        && !Number.isInteger(value)
    ) {

        return unavailableReception(
            analysisId,
            "invalid_data"
        );
    }

    const text = value.toLocaleString(
        "en-US",
        {
            minimumFractionDigits:
                definition.minimumFractionDigits,

            maximumFractionDigits:
                definition.maximumFractionDigits
        }
    ) + definition.suffix;


    // Reliability values remain unmodified. Only the
    // graphical representation is bounded.

    const barPercentage =
        analysisId === "reception_reliability"
            ? Math.min(value, 100)
            : null;


    const description = [

        `${definition.label}: ${text}`,

        `Reporting window: ${
            result.window_seconds / 60
        } minutes`,

        `Reception events evaluated: ${
            result.observation_count
        }`
    ];

    if (
        analysisId === "reception_reliability"
        && value > 100
    ) {

        description.push(
            "Reliability exceeds nominal expected cadence."
        );
    }

    if (result.result_observed_at !== null) {

        const observedAt = new Date(
            result.result_observed_at
        );

        if (Number.isFinite(observedAt.getTime())) {

            description.push(
                "Result observation: "
                + observedAt.toLocaleString()
            );
        }
    }

    return {

        analysisId,

        label: definition.label,

        status: "valid",

        text,

        numericValue: value,

        barPercentage,

        description: description.join("\n")
    };
}
