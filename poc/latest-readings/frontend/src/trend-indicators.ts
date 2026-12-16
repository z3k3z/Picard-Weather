/**
 * Picard Weather - Trend Indicator Presentation
 *
 * Role
 * ----
 * Translate backend-generated analytical trend results
 * into accessible graphical presentation elements.
 *
 * Responsibilities
 * ----------------
 * - Render supported backend trend classifications.
 * - Represent analytical result availability and validity.
 * - Preserve the established trend indicator graphics.
 * - Provide accessible labels and descriptive tooltips.
 * - Suppress indicators for non-applicable analyses.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve analytical information,
 * select analytical reporting windows, classify trends,
 * assess snapshot freshness or maintain historical
 * observations.
 *
 * Requirements
 * ------------
 * - The backend remains the authority for trend
 *   classification.
 * - Analytical status takes precedence over result value.
 * - Unavailable information must not imply stability.
 * - Unrecognized classifications must be represented
 *   as invalid rather than silently accepted.
 * - Indicators must include accessible descriptions.
 *
 * Semantics
 * ---------
 * A missing result represents unavailable analytical
 * information for an otherwise applicable trend.
 *
 * Insufficient data and missing results share a neutral
 * graphical representation but retain distinct labels.
 *
 * Stale data represents a backend-reported analytical
 * status, not frontend assessment of snapshot age.
 *
 * Not-applicable results produce no indicator.
 *
 * Design Decisions
 * ----------------
 * Existing SVG paths and classification labels are
 * retained from the previous frontend analytics POC.
 *
 * SVG construction uses DOM namespace APIs.
 *
 * Presentation definitions are independent of
 * analytical classification algorithms.
 *
 * The renderer defensively checks received trend values
 * because TypeScript contracts do not provide runtime
 * validation.
 *
 * POC Limitations
 * ---------------
 * No interactive trend history or graphical legend
 * is provided by this module.
 *
 * Snapshot-level freshness is handled separately.
 *
 * Migration Considerations
 * ------------------------
 * Formal frontend engineering may consolidate SVG
 * indicators into a shared presentation library.
 *
 * Future implementations may provide configurable
 * accessibility descriptions, localization and
 * analytical detail views.
 */

import type {
    AnalyticalResult,
    Trend
} from "./analysis-models";


interface IndicatorDefinition {

    label: string;
    path: string;
}


type IndicatorKind =
    | Trend
    | "unavailable"
    | "insufficient_data"
    | "stale_data"
    | "invalid_data";


const INDICATORS: Record<
    IndicatorKind,
    IndicatorDefinition
> = {

    stable: {
        label: "Stable",
        path: "M3 12 H29"
    },

    plateauing_up: {
        label: "Plateauing upward",
        path: "M3 21 C10 6 19 4 29 4"
    },

    plateauing_down: {
        label: "Plateauing downward",
        path: "M3 3 C10 18 19 20 29 20"
    },

    transitioning_up: {
        label: "Transitioning upward",
        path: "M3 21 L29 3"
    },

    transitioning_down: {
        label: "Transitioning downward",
        path: "M3 3 L29 21"
    },

    variable: {
        label: "Variable",
        path: "M3 12 L9 4 L16 20 L23 4 L29 12"
    },

    unavailable: {
        label: "Trend unavailable",
        path: "M3 12 H7 M14 12 H18 M25 12 H29"
    },

    insufficient_data: {
        label: "Insufficient data",
        path: "M3 12 H7 M14 12 H18 M25 12 H29"
    },

    stale_data: {
        label: "Stale data",
        path: "M16 3 A9 9 0 1 1 16 21 "
            + "A9 9 0 1 1 16 3 Z "
            + "M16 6 V12 L21 15"
    },

    invalid_data: {
        label: "Invalid trend data",
        path: "M16 3 L28 21 H4 Z "
            + "M16 9 V14 M16 17 V18"
    }
};


const SVG_NS = "http://www.w3.org/2000/svg";


/**
 * Determine whether a received value represents a
 * supported backend trend classification.
 *
 * Availability and validity statuses are deliberately
 * excluded from the trend classification vocabulary.
 */

function isTrend(value: unknown): value is Trend {

    switch (value) {

        case "stable":
        case "plateauing_up":
        case "plateauing_down":
        case "transitioning_up":
        case "transitioning_down":
        case "variable":

            return true;

        default:

            return false;
    }
}


/**
 * Resolve the presentation indicator for an applicable
 * analytical trend result.
 *
 * Undefined represents a missing analytical result.
 *
 * Null return value represents an explicitly
 * non-applicable analysis.
 *
 * Analytical status takes precedence over classification.
 */

export function resolveTrendIndicator(
    result: Readonly<AnalyticalResult> | undefined
): IndicatorKind | null {

    if (result === undefined) {

        return "unavailable";
    }

    if (result.analysis_id !== "trend") {

        return "invalid_data";
    }

    switch (result.status) {

        case "not_applicable":

            return null;

        case "insufficient_data":

            return "insufficient_data";

        case "stale_data":

            return "stale_data";

        case "invalid_data":

            return "invalid_data";

        case "valid":

            return isTrend(result.value)
                ? result.value
                : "invalid_data";

        default:

            return "invalid_data";
    }
}


/**
 * Construct an accessible trend indicator.
 *
 * The caller is responsible for determining measurement
 * applicability and locating the relevant analytical
 * result.
 *
 * Missing information produces a neutral unavailable
 * indicator for an applicable measurement.
 */

export function createTrendIndicator(
    result: Readonly<AnalyticalResult> | undefined
): HTMLElement | null {

    const kind = resolveTrendIndicator(result);

    if (kind === null) {

        return null;
    }

    const definition = INDICATORS[kind];

    const indicator = document.createElement("span");

    indicator.className =
        `trend-indicator trend-${kind}`;

    indicator.title = definition.label;

    indicator.setAttribute("role", "img");

    indicator.setAttribute(
        "aria-label",
        definition.label
    );

    const svg = document.createElementNS(
        SVG_NS,
        "svg"
    );

    svg.setAttribute("viewBox", "0 0 32 24");

    svg.setAttribute("aria-hidden", "true");

    const path = document.createElementNS(
        SVG_NS,
        "path"
    );

    path.setAttribute("d", definition.path);

    path.setAttribute("fill", "none");

    path.setAttribute("stroke", "currentColor");

    path.setAttribute("stroke-width", "2");

    path.setAttribute("stroke-linecap", "round");

    path.setAttribute("stroke-linejoin", "round");

    svg.appendChild(path);

    indicator.appendChild(svg);

    return indicator;
}
