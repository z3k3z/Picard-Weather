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
 * - Render available environmental measurements.
 * - Present independent retrieval status information.
 * - Coordinate application shutdown.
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
 * - Preserve existing environmental measurement presentation.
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
 * POC Limitations
 * ---------------
 * Rendering uses direct DOM construction.
 *
 * Analytical result presentation is introduced separately
 * from polling and state integration.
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
    LatestReadings,
    SensorReadings,
    Measurement
} from "./models";

import type {
    AnalysisResponse
} from "./analysis-models";

import {
    formatLabel,
    formatValue,
    formatObservationAge
} from "./formatters";

import {
    supportsTrend,
    getTrendResult
} from "./analysis-presentation";

import {
    createTrendIndicator
} from "./trend-indicators";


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


/**
 * Construct a measurement row using the latest accepted
 * environmental measurement and available backend analytics.
 *
 * Trend applicability is independent of analytical snapshot
 * availability. Applicable measurements display a neutral
 * indicator when analytical information is absent.
 *
 * Retained analytical results remain accessible during
 * communication failures. Snapshot freshness presentation
 * is managed separately.
 */

function createMeasurementRow(
    sensorId: string,
    measurement: Measurement
): HTMLTableRowElement {

    const row = document.createElement("tr");

    row.insertCell().textContent =
        formatLabel(measurement.measurement_id);

    const valueCell = row.insertCell();

    const valueContainer =
        document.createElement("span");

    valueContainer.className = "measurement-value";

    const valueText = document.createElement("span");

    valueText.textContent = formatValue(measurement);

    valueContainer.appendChild(valueText);

    // Presentation applicability is determined independently
    // of whether an analytical snapshot has been accepted.

    if (
        supportsTrend(
            sensorId,
            measurement.measurement_id
        )
    ) {

        const index =
            state.analysis.data?.index ?? null;

        const result = getTrendResult(
            index,
            sensorId,
            measurement.measurement_id
        );

        const indicator =
            createTrendIndicator(result);

        if (indicator !== null) {

            valueContainer.appendChild(indicator);
        }
    }

    valueCell.appendChild(valueContainer);

    const observedCell = row.insertCell();

    observedCell.textContent =
        formatObservationAge(measurement.observed_at);

    if (measurement.observed_at !== null) {

        observedCell.title =
            new Date(
                measurement.observed_at
            ).toLocaleString();
    }

    return row;
}


function createSensorTable(
    sensor: SensorReadings
): HTMLElement {

    const section = document.createElement("section");

    section.className = "sensor";

    const heading = document.createElement("h3");

    heading.textContent = sensor.sensor_name;

    const identity = document.createElement("p");

    identity.className = "sensor-id";

    identity.textContent = sensor.sensor_id;

    const table = document.createElement("table");

    const header = table.createTHead().insertRow();

    for (const label of [
        "Measurement",
        "Value",
        "Observed"
    ]) {

        const cell = document.createElement("th");

        cell.scope = "col";

        cell.textContent = label;

        header.appendChild(cell);
    }

    const body = table.createTBody();

    for (const measurement of sensor.measurements) {

        body.appendChild(
            createMeasurementRow(
                sensor.sensor_id,
                measurement
            )
        );
    }

    section.append(heading, identity, table);

    return section;
}


function renderReadings(): void {

    const readings = state.latest.data;

    if (readings === null) {
        return;
    }

    sensorsElement.replaceChildren(
        ...readings.sensors.map(createSensorTable)
    );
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
}


function stopApplication(): void {

    latestPoller.stop();

    analysisPoller.stop();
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
