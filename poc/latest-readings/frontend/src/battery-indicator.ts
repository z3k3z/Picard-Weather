/**
 * Picard Weather - Battery Status Presentation
 *
 * Role
 * ----
 * Present the reported battery condition of an
 * environmental sensor.
 *
 * Responsibilities
 * ----------------
 * - Resolve reported battery condition.
 * - Construct accessible graphical indicators.
 * - Distinguish low, unavailable and invalid states.
 * - Preserve battery observation timestamp information.
 *
 * Scope Boundaries
 * ----------------
 * This module does not estimate battery capacity,
 * remaining service life, electrical characteristics
 * or observation freshness.
 *
 * Requirements
 * ------------
 * - Interpret Boolean battery status explicitly.
 * - Never interpret missing information as battery OK.
 * - Never interpret non-Boolean values through truthiness.
 * - Distinguish reported battery condition from
 *   quantitative battery charge information.
 * - Provide accessible status descriptions.
 *
 * Semantics
 * ---------
 * True indicates that the sensor reports acceptable
 * battery condition.
 *
 * False indicates that the sensor reports low battery.
 *
 * Missing measurements and null values indicate
 * unavailable battery information.
 *
 * Unexpected measurement identifiers or non-Boolean
 * values indicate invalid battery information.
 *
 * Design Decisions
 * ----------------
 * Battery indicators use SVG graphics consistent
 * with the existing trend indicator implementation.
 *
 * Shape, color and accessible descriptions distinguish
 * battery conditions.
 *
 * The battery OK graphic is symbolic and does not
 * represent measured battery charge percentage.
 *
 * POC Limitations
 * ---------------
 * No remaining battery life estimation is supported.
 *
 * No battery-specific staleness threshold is applied.
 *
 * Snapshot and observation freshness presentation
 * is handled separately.
 *
 * Migration Considerations
 * ------------------------
 * Future sensors may publish quantitative battery
 * measurements or additional power supply diagnostics.
 *
 * Formal engineering may introduce battery-specific
 * freshness policies and notification integration.
 */

import type { Measurement } from "./models";


export type BatteryStatus =
    | "ok"
    | "low"
    | "unavailable"
    | "invalid";


interface BatteryDefinition {

    readonly label: string;
    readonly path: string;
}


const BATTERY_DEFINITIONS:
    Record<BatteryStatus, BatteryDefinition> = {

    ok: {

        label: "Battery OK",

        path: "M3 6 H26 V18 H3 Z "
            + "M29 10 V14 "
            + "M8 10 V14 "
            + "M14 10 V14 "
            + "M20 10 V14"
    },

    low: {

        label: "Battery low",

        path: "M3 6 H26 V18 H3 Z "
            + "M29 10 V14 "
            + "M8 10 V14"
    },

    unavailable: {

        label: "Battery status unavailable",

        path: "M3 6 H26 V18 H3 Z "
            + "M29 10 V14 "
            + "M11 10 C11 7 19 7 19 10 "
            + "C19 12 15 12 15 13 "
            + "M15 15.5 V16"
    },

    invalid: {

        label: "Invalid battery status",

        path: "M16 3 L28 21 H4 Z "
            + "M16 9 V14 "
            + "M16 17 V18"
    }
};


const SVG_NS = "http://www.w3.org/2000/svg";


/**
 * Resolve reported battery condition.
 *
 * Explicit Boolean comparisons prevent missing or
 * malformed information from being interpreted as
 * acceptable battery condition.
 */

export function resolveBatteryStatus(
    measurement: Readonly<Measurement> | undefined
): BatteryStatus {

    if (measurement === undefined) {

        return "unavailable";
    }

    if (measurement.measurement_id !== "battery_ok") {

        return "invalid";
    }

    if (measurement.value === null) {

        return "unavailable";
    }

    if (measurement.value === true) {

        return "ok";
    }

    if (measurement.value === false) {

        return "low";
    }

    return "invalid";
}


/**
 * Construct an accessible battery status indicator.
 *
 * The original observation timestamp is preserved
 * for subsequent freshness presentation.
 */

export function createBatteryIndicator(
    measurement: Readonly<Measurement> | undefined
): HTMLElement {

    const status = resolveBatteryStatus(measurement);

    const definition = BATTERY_DEFINITIONS[status];

    const indicator = document.createElement("span");

    indicator.className =
        `battery-indicator battery-${status}`;

    indicator.dataset.batteryStatus = status;

    indicator.setAttribute("role", "img");

    indicator.setAttribute(
        "aria-label",
        definition.label
    );

    const description = [definition.label];

    const timestamp =
        measurement?.observed_at ?? null;

    if (timestamp !== null) {

        indicator.dataset.batteryObservedAt =
            timestamp;

        const observedAt = new Date(timestamp);

        if (Number.isFinite(observedAt.getTime())) {

            description.push(
                "Observed: "
                + observedAt.toLocaleString()
            );

        } else {

            description.push(
                "Invalid observation timestamp"
            );
        }

    } else {

        description.push(
            "Observation timestamp unavailable"
        );
    }

    indicator.title = description.join("\n");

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
