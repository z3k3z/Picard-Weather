import "./style.css";

import { getLatestReadings } from "./api";

import type {
    LatestReadings,
    SensorReadings,
    Measurement
} from "./models";

import {
    formatLabel,
    formatValue,
    formatObservationAge
} from "./formatters";

const REFRESH_INTERVAL_MS = 15000;

function requireElement(id: string): HTMLElement {
    const element = document.getElementById(id);

    if (!element) {
        throw new Error(`Missing element: ${id}`);
    }

    return element;
}

const sensorsElement = requireElement("sensors");
const statusElement = requireElement("status");

function createMeasurementRow(
    measurement: Measurement
): HTMLTableRowElement {

    const row = document.createElement("tr");

    row.insertCell().textContent =
        formatLabel(measurement.measurement_id);

    row.insertCell().textContent =
        formatValue(measurement);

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
            createMeasurementRow(measurement)
        );
    }

    section.append(heading, identity, table);

    return section;
}

function render(readings: LatestReadings): void {

    sensorsElement.replaceChildren(
        ...readings.sensors.map(createSensorTable)
    );
}

async function refresh(): Promise<void> {

    try {
        const readings = await getLatestReadings();

        render(readings);

        statusElement.textContent =
            `Last refreshed: ${new Date().toLocaleString()}`
            + ` | Schema ${readings.schema_version}`;

    } catch (error) {

        statusElement.textContent =
            `Unable to refresh readings: ${String(error)}`;

    } finally {

        window.setTimeout(
            refresh,
            REFRESH_INTERVAL_MS
        );
    }
}

void refresh();
