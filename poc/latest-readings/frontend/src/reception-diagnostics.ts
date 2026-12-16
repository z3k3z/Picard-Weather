/**
 * Picard Weather - Reception Diagnostics Presentation
 *
 * Role
 * ----
 * Construct expandable sensor reception diagnostics
 * using backend-generated analytical results.
 *
 * Responsibilities
 * ----------------
 * - Present detailed reception statistics.
 * - Compare configured reception reporting windows.
 * - Preserve analytical result availability and status.
 * - Expose analytical metadata through tooltips.
 * - Provide accessible expansion and collapse controls.
 * - Accept externally maintained expansion state.
 *
 * Scope Boundaries
 * ----------------
 * This module does not calculate reception statistics,
 * classify reception quality, retrieve information,
 * maintain application state or persist user preferences.
 *
 * Requirements
 * ------------
 * - Present five diagnostic statistics for each
 *   configured reception reporting window.
 * - Preserve independent result availability.
 * - Distinguish valid zero values from unavailable data.
 * - Suppress presentation for non-applicable sensors.
 * - Support keyboard-accessible expansion controls.
 * - Support restoration of expansion state following
 *   sensor card reconstruction.
 *
 * Semantics
 * ---------
 * Diagnostic values represent backend-generated
 * analytical results for the selected reporting windows.
 *
 * Expected transmission counts may be fractional.
 *
 * Maximum reception gap describes the longest interval
 * between received transmissions within the window.
 *
 * Reception statistics cannot independently distinguish
 * radio-frequency reception loss from acquisition outages.
 *
 * Expansion state describes presentation only and has
 * no effect on analytical execution or data retrieval.
 *
 * Design Decisions
 * ----------------
 * Native HTML details and summary elements provide
 * expansion controls without custom interaction logic.
 *
 * A compact comparison table presents corresponding
 * statistics across the two reporting windows.
 *
 * Reception lookup and formatting are delegated to
 * previously established presentation components.
 *
 * Expansion state is supplied by the caller so that
 * reconstructed cards can restore previous user state.
 *
 * DOM data attributes preserve sensor, analytical and
 * reporting window identities for verification.
 *
 * POC Limitations
 * ---------------
 * Diagnostic reporting windows are statically configured.
 *
 * Detailed metadata is presented through native tooltips.
 *
 * Expansion state is not persisted by this component.
 *
 * Snapshot-level freshness is handled separately.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce configurable
 * diagnostic views, additional reception metrics,
 * historical diagnostics and persistent user preferences.
 *
 * Future sensor card navigation must distinguish
 * diagnostic interactions from history view navigation.
 */

import type {
    AnalysisIndex
} from "./analysis-index";

import type {
    ReceptionAnalysisId,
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


interface DiagnosticDefinition {

    readonly analysisId: ReceptionAnalysisId;
    readonly label: string;
}


/**
 * Diagnostic presentation order.
 *
 * Reception reliability is omitted because it is
 * already presented in the primary reception summary.
 */

const DIAGNOSTICS:
    ReadonlyArray<DiagnosticDefinition> = [

    {
        analysisId: "expected_transmission_count",
        label: "Expected transmissions"
    },

    {
        analysisId: "received_transmission_count",
        label: "Received transmissions"
    },

    {
        analysisId: "mean_reception_interval",
        label: "Mean reception interval"
    },

    {
        analysisId: "maximum_reception_gap",
        label: "Maximum reception gap"
    },

    {
        analysisId: "expected_transmission_interval",
        label: "Nominal transmission interval"
    }
];


const WINDOW_LABELS:
    Record<ReceptionWindow, string> = {

    600: "10 min",

    86400: "24h"
};


/**
 * Construct a diagnostic value cell.
 *
 * Analytical status resolution and numeric formatting
 * are delegated to the reception formatting component.
 */

function createDiagnosticCell(
    sensorId: string,
    analysisId: ReceptionAnalysisId,
    windowSeconds: ReceptionWindow,
    index: AnalysisIndex | null
): HTMLTableCellElement {

    const result = getReceptionResult(
        index,
        sensorId,
        analysisId,
        windowSeconds
    );

    const formatted = formatReception(
        result,
        analysisId
    );

    const cell = document.createElement("td");

    cell.className = "reception-diagnostic-value";

    cell.dataset.analysisId = analysisId;

    cell.dataset.windowSeconds =
        String(windowSeconds);

    cell.dataset.receptionStatus =
        formatted.status;

    cell.textContent = formatted.text;

    cell.title = formatted.description;

    if (formatted.status !== "valid") {

        cell.classList.add(
            "reception-diagnostic-unavailable"
        );
    }

    return cell;
}


/**
 * Construct a comparison table for detailed reception
 * statistics.
 */

function createDiagnosticTable(
    sensorId: string,
    index: AnalysisIndex | null
): HTMLTableElement {

    const table = document.createElement("table");

    table.className = "reception-diagnostics-table";

    table.setAttribute(
        "aria-label",
        "Reception statistics by reporting window"
    );


    const header = table.createTHead().insertRow();

    const statisticHeading =
        document.createElement("th");

    statisticHeading.scope = "col";

    statisticHeading.textContent = "Statistic";

    header.appendChild(statisticHeading);


    for (const windowSeconds of
        RECEPTION_WINDOWS_SECONDS) {

        const heading = document.createElement("th");

        heading.scope = "col";

        heading.textContent =
            WINDOW_LABELS[windowSeconds];

        header.appendChild(heading);
    }


    const body = table.createTBody();

    for (const definition of DIAGNOSTICS) {

        const row = body.insertRow();

        row.dataset.analysisId =
            definition.analysisId;

        const label = document.createElement("th");

        label.scope = "row";

        label.textContent = definition.label;

        row.appendChild(label);


        for (const windowSeconds of
            RECEPTION_WINDOWS_SECONDS) {

            row.appendChild(
                createDiagnosticCell(
                    sensorId,
                    definition.analysisId,
                    windowSeconds,
                    index
                )
            );
        }
    }

    return table;
}


/**
 * Construct expandable reception diagnostics.
 *
 * A null analytical index represents the absence of
 * an accepted analytical snapshot.
 *
 * InitiallyExpanded permits the caller to restore
 * previously established presentation state.
 *
 * Null return value indicates that reception
 * diagnostics are not applicable to this sensor.
 */

export function createReceptionDiagnostics(
    sensorId: string,
    index: AnalysisIndex | null,
    initiallyExpanded = false
): HTMLDetailsElement | null {

    if (!supportsReception(sensorId)) {

        return null;
    }

    const details = document.createElement("details");

    details.className = "reception-diagnostics";

    details.dataset.sensorId = sensorId;

    details.open = initiallyExpanded;


    const summary = document.createElement("summary");

    summary.className =
        "reception-diagnostics-toggle";

    summary.textContent = "Reception diagnostics";

    details.appendChild(summary);


    details.appendChild(
        createDiagnosticTable(
            sensorId,
            index
        )
    );


    const note = document.createElement("p");

    note.className = "reception-diagnostics-note";

    note.textContent =
        "Statistics reflect received transmissions "
        + "and nominal sensor cadence.";

    details.appendChild(note);

    return details;
}
