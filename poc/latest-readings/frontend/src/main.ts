/**
 * Picard Weather - Frontend Application Entry Point
 *
 * Role
 * ----
 * Coordinate frontend application lifecycle, independent
 * data retrieval, application state and presentation.
 *
 * Responsibilities
 * ----------------
 * - Construct application state.
 * - Configure and start independent API pollers.
 * - Accept successful retrieval results.
 * - Record retrieval failures.
 * - Coordinate sensor-oriented dashboard presentation.
 * - Present independent retrieval status information.
 * - Coordinate application shutdown.
 * - Preserve user-controlled presentation preferences
 *   across dashboard reconstruction.
 *
 * Scope Boundaries
 * ----------------
 * This module does not implement historical retrieval,
 * analytical algorithms or API transport semantics.
 *
 * Requirements
 * ------------
 * - Retrieve latest readings and analytics independently.
 * - Initiate both retrievals during application startup.
 * - Preserve previously accepted data following failures.
 * - Distinguish analytical unavailability from errors.
 * - Accept snapshots following backend restarts.
 * - Present independently accepted environmental
 *   measurements and backend analytical information.
 *
 * Semantics
 * ---------
 * Successful HTTP retrieval does not establish temporal
 * freshness of received observations or analytical results.
 *
 * Analytical snapshots and indexes are accepted together.
 *
 * Retrieval failures update communication status without
 * discarding previously accepted information.
 *
 * Design Decisions
 * ----------------
 * Independent Poller instances manage retrieval scheduling.
 *
 * ApplicationState owns accepted data and communication
 * state independently of presentation.
 *
 * Latest-reading retrieval uses a 15-second fixed delay.
 *
 * Analytical retrieval uses a 60-second fixed delay.
 *
 * Both retrieval paths use a five-second request timeout.
 *
 * Sensor card construction is delegated to a dedicated
 *  presentation module.
 *
 * The application entry point coordinates presentation
 *  replacement but does not construct measurement-level
 *  DOM elements.
 *
 * PresentationState maintains user-controlled display
 * preferences independently of retrieved application data.
 *
 * Diagnostic expansion preferences are captured directly
 * from the existing DOM before presentation replacement.
 *
 * POC Limitations
 * ---------------
 * Rendering uses direct DOM construction.
 *
 * Status timestamps currently describe retrieval events
 * and analytical evaluation boundaries.
 *
 * No document visibility optimization is implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal frontend engineering may introduce shared
 * application lifecycle management, component-based
 * rendering and reactive state subscriptions.
 */

import "./style.css";

import { getLatestReadings } from "./api";

import {
    getAnalysis,
    AnalysisUnavailableError
} from "./analysis-api";

import { ApplicationState } from "./app-state";

import { Poller } from "./poller";

import type {
    AnalysisResponse
} from "./analysis-models";

import type {
    LatestReadings
} from "./models";

import {
    createSensorCard
} from "./sensor-card";

import {
    PresentationState
} from "./presentation-state";

import { HistoryView } from "./history-view";

const LATEST_REFRESH_INTERVAL_MS = 15000;

const ANALYSIS_REFRESH_INTERVAL_MS = 60000;

const REQUEST_TIMEOUT_MS = 5000;


function requireElement(id: string): HTMLElement {

    const element = document.getElementById(id);

    if (!element) {

        throw new Error(`Missing element: ${id}`);
    }

    return element;
}


const sensorsElement = requireElement("sensors");

const statusElement = requireElement("status");

const analysisStatusElement = requireElement(
    "analysis-status"
);


const state = new ApplicationState();

const presentationState = new PresentationState();

const historyView = new HistoryView(
    requireElement("history-status"),
    requireElement("history-plots")
);

/**
 * Capture user-controlled presentation preferences
 * from the currently displayed sensor cards.
 *
 * Diagnostic expansion state is captured immediately
 * before DOM replacement to ensure that the most recent
 * user interaction is preserved.
 *
 * Reading the native details.open property avoids
 * dependence on asynchronous toggle events originating
 * from previously reconstructed elements.
 *
 * Only operational sensor cards are inspected.
 */

function capturePresentationState(): void {

    const diagnostics =
        sensorsElement.querySelectorAll<HTMLDetailsElement>(
            ".reception-diagnostics"
        );

    for (const section of diagnostics) {

        const sensorId = section.dataset.sensorId;

        if (sensorId === undefined) {

            continue;
        }

        presentationState.setDiagnosticsExpanded(
            sensorId,
            section.open
        );
    }
}

/**
 * Render sensor cards using independently accepted
 * latest readings, backend analytical information
 * and user-controlled presentation preferences.
 *
 * Latest readings establish the sensor inventory and
 * current measurement values.
 *
 * Analytical information may be unavailable or represent
 * a different temporal evaluation boundary.
 *
 * Existing presentation preferences are captured before
 * reconstruction and restored in replacement cards.
 *
 * This function does not initiate retrieval or execute
 * analytical calculations.
 */

function renderReadings(): void {

    const readings = state.latest.data;

    if (readings === null) {

        return;
    }


    // Preserve presentation preferences before replacing
    // any existing sensor card elements.

    capturePresentationState();


    const index =
        state.analysis.data?.index ?? null;


    const cards = readings.sensors.map(
        sensor => createSensorCard(
            sensor,
            index,
            presentationState.isDiagnosticsExpanded(
                sensor.sensor_id
            )
        )
    );


    sensorsElement.replaceChildren(...cards);
}

function renderLatestStatus(): void {

    const latest = state.latest;

    if (latest.status === "initializing") {

        statusElement.textContent =
            "Loading readings...";

        return;
    }

    if (latest.status === "available") {

        statusElement.textContent =
            "Last readings retrieval: "
            + new Date(
                latest.lastSuccessAt!
            ).toLocaleString()
            + ` | Schema ${latest.data!.schema_version}`;

        return;
    }

    statusElement.textContent =
        `Unable to refresh readings: ${latest.error}`;

    if (latest.data !== null) {

        statusElement.textContent +=
            " | Retaining previous readings";
    }
}


function renderAnalysisStatus(): void {

    const analysis = state.analysis;

    if (analysis.status === "initializing") {

        analysisStatusElement.textContent =
            "Loading analytical information...";

        return;
    }

    if (analysis.status === "available") {

        const { snapshot, index } = analysis.data!;

        analysisStatusElement.textContent =
            `Analytics generation ${snapshot.generation}`
            + ` | ${index.size} results`
            + " | Evaluated: "
            + new Date(
                snapshot.evaluation_time
            ).toLocaleString();

        return;
    }

    if (analysis.status === "unavailable") {

        analysisStatusElement.textContent =
            "Analytical information temporarily unavailable";

    } else {

        analysisStatusElement.textContent =
            `Unable to refresh analytics: ${analysis.error}`;
    }

    if (analysis.data !== null) {

        const snapshot = analysis.data.snapshot;

        analysisStatusElement.textContent +=
            ` | Retaining generation ${snapshot.generation}`
            + " | Evaluated: "
            + new Date(
                snapshot.evaluation_time
            ).toLocaleString();
    }
}


/**
 * Latest environmental measurement retrieval.
 */

const latestPoller = new Poller<LatestReadings>({

    intervalMs: LATEST_REFRESH_INTERVAL_MS,

    timeoutMs: REQUEST_TIMEOUT_MS,

    retrieve: getLatestReadings,

    onSuccess: readings => {

        state.acceptLatest(readings);

        renderReadings();

        renderLatestStatus();
    },

    onError: error => {

        state.failLatest(error);

        renderLatestStatus();
    }
});


/**
 * Independent backend analytical snapshot retrieval.
 */

const analysisPoller = new Poller<AnalysisResponse>({

    intervalMs: ANALYSIS_REFRESH_INTERVAL_MS,

    timeoutMs: REQUEST_TIMEOUT_MS,

    retrieve: getAnalysis,

    onSuccess: snapshot => {

        // Index construction must succeed before replacing
        // the previously accepted analytical snapshot.

        state.acceptAnalysis(snapshot);

        // Analytical presentation must update independently
        // of the latest-readings retrieval schedule.
        //
        // Rendering uses the most recently accepted readings
        // and does not initiate additional API requests.

        renderReadings();

        renderAnalysisStatus();
    },

    onError: error => {

        if (error instanceof AnalysisUnavailableError) {

            state.unavailableAnalysis(error);

        } else {

            state.failAnalysis(error);
        }

        renderAnalysisStatus();
    }
});


function startApplication(): void {

    latestPoller.start();

    analysisPoller.start();

    historyView.start();
}


function stopApplication(): void {

    latestPoller.stop();

    analysisPoller.stop();

    historyView.stop();
}


// Stop retrieval when leaving the application.
// Preserve polling when the page enters the browser's
// back-forward cache so restored pages remain functional.

window.addEventListener("pagehide", event => {

    if (!event.persisted) {

        stopApplication();
    }
});


startApplication();
