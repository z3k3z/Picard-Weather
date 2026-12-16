/**
 * Picard Weather - Reception Reliability Summary
 *
 * Role
 * ----
 * Construct a compact graphical summary of backend-
 * generated sensor reception reliability.
 *
 * Responsibilities
 * ----------------
 * - Present configured reception reporting windows.
 * - Render formatted reception reliability values.
 * - Render bounded graphical reliability bars.
 * - Represent unavailable and invalid analytical results.
 * - Provide accessible graphical descriptions.
 * - Preserve result identity for presentation verification.
 *
 * Scope Boundaries
 * ----------------
 * This module does not calculate reception reliability,
 * estimate expected transmissions, classify reception
 * quality, retrieve information, schedule refreshes or
 * maintain application state.
 *
 * Requirements
 * ------------
 * - Support 10-minute and 24-hour reporting windows.
 * - Preserve numerical reliability exceeding 100 percent.
 * - Distinguish valid zero reception from unavailable data.
 * - Respect backend analytical result statuses.
 * - Support presentation before analytical retrieval.
 * - Suppress presentation for non-applicable sensors.
 * - Avoid modifying source analytical information.
 *
 * Semantics
 * ---------
 * Numerical reliability is supplied by the backend.
 *
 * The graphical bar is bounded at 100 percent and
 * represents presentation rather than a modified
 * analytical value.
 *
 * A valid zero result produces an empty reliability bar.
 *
 * Unavailable analytical information produces a status
 * description without a reliability bar.
 *
 * Reporting windows are independently available.
 *
 * Design Decisions
 * ----------------
 * Native HTML meter elements provide bounded graphical
 * representation and accessibility semantics.
 *
 * Reception formatting and status resolution are
 * delegated to the existing reception formatter.
 *
 * Reporting window identifiers are retained in DOM
 * data attributes for targeted verification and updates.
 *
 * A consistent graphical color avoids introducing
 * unsupported reception quality classifications.
 *
 * POC Limitations
 * ---------------
 * Reception quality thresholds are not defined.
 *
 * Expanded reception diagnostics are implemented
 * separately.
 *
 * Snapshot-level freshness is handled separately.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce configurable
 * reporting windows, reception quality policies,
 * shared graphical components and incremental
 * presentation updates.
 */

import type {
    AnalysisIndex
} from "./analysis-index";

import type {
    ReceptionWindow
} from "./analysis-presentation";

import {
    supportsReception,
    getReceptionResult,
    RECEPTION_WINDOWS_SECONDS
} from "./analysis-presentation";

import {
    formatReception
} from "./reception-formatters";

import type {
    FormattedReception
} from "./reception-formatters";


const WINDOW_LABELS:
    Record<ReceptionWindow, string> = {

    600: "Last 10 minutes",

    86400: "Last 24 hours"
};


/**
 * Construct a graphical reliability bar.
 *
 * A null bar percentage indicates unavailable or
 * unusable analytical information.
 *
 * Valid zero reception produces a meter with value zero.
 */

function createReliabilityBar(
    formatted: FormattedReception,
    windowLabel: string
): HTMLMeterElement | null {

    if (formatted.barPercentage === null) {

        return null;
    }

    const meter = document.createElement("meter");

    meter.className = "reception-reliability-bar";

    meter.min = 0;

    meter.max = 100;

    meter.value = formatted.barPercentage;

    meter.setAttribute(
        "aria-label",
        `${windowLabel} reception reliability`
    );

    // Preserve the reported numerical reliability in
    // accessible text even when its graphical value
    // is bounded at 100 percent.

    meter.setAttribute(
        "aria-valuetext",
        formatted.text
    );

    meter.textContent = formatted.text;

    return meter;
}


/**
 * Construct reliability presentation for one reporting
 * window.
 *
 * Each reporting window is independently resolved.
 * An unavailable result does not suppress information
 * associated with another window.
 */

function createReliabilityWindow(
    sensorId: string,
    windowSeconds: ReceptionWindow,
    index: AnalysisIndex | null
): HTMLElement {

    const result = getReceptionResult(
        index,
        sensorId,
        "reception_reliability",
        windowSeconds
    );

    const formatted = formatReception(
        result,
        "reception_reliability"
    );

    const windowLabel = WINDOW_LABELS[windowSeconds];


    const container = document.createElement("div");

    container.className = "reception-window";

    container.dataset.windowSeconds =
        String(windowSeconds);

    container.dataset.receptionStatus =
        formatted.status;

    container.title = formatted.description;


    const label = document.createElement("span");

    label.className = "reception-window-label";

    label.textContent = windowLabel;


    const value = document.createElement("span");

    value.className = "reception-reliability-value";

    value.textContent = formatted.text;

    if (formatted.status !== "valid") {

        value.classList.add(
            "reception-value-unavailable"
        );
    }

    container.append(label, value);


    const meter = createReliabilityBar(
        formatted,
        windowLabel
    );

    if (meter !== null) {

        container.appendChild(meter);
    }

    return container;
}


/**
 * Construct a complete reception reliability summary
 * for an applicable sensor.
 *
 * A null index represents the absence of an accepted
 * analytical snapshot.
 *
 * Null return value indicates that reception
 * presentation is not applicable to this sensor.
 */

export function createReceptionSummary(
    sensorId: string,
    index: AnalysisIndex | null
): HTMLElement | null {

    if (!supportsReception(sensorId)) {

        return null;
    }

    const section = document.createElement("section");

    section.className = "reception-summary";

    section.dataset.sensorId = sensorId;


    const heading = document.createElement("h4");

    heading.className = "reception-summary-title";

    heading.textContent = "Reception reliability";

    section.appendChild(heading);


    const windows = document.createElement("div");

    windows.className = "reception-windows";

    for (const windowSeconds of
        RECEPTION_WINDOWS_SECONDS) {

        windows.appendChild(
            createReliabilityWindow(
                sensorId,
                windowSeconds,
                index
            )
        );
    }

    section.appendChild(windows);

    return section;
}
