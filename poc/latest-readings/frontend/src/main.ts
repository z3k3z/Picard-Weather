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

import { ObservationHistory } from "./history";
import { classifyTrend } from "./trends";
import { createTrendIndicator } from "./trend-indicators";

const REFRESH_INTERVAL_MS = 15000;

const observationHistory = new ObservationHistory();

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
    sensorId: string,
    measurement: Measurement
): HTMLTableRowElement {

    const row = document.createElement("tr");

    row.insertCell().textContent =
        formatLabel(measurement.measurement_id);

    // Measurement value and trend indicator.

    const valueCell = row.insertCell();

    const valueContainer = document.createElement("span");
    valueContainer.className = "measurement-value";

    const valueText = document.createElement("span");
    valueText.textContent = formatValue(measurement);

    valueContainer.appendChild(valueText);

    const history = observationHistory.get(
        sensorId,
        measurement.measurement_id
    );

    const trend = classifyTrend(
        measurement.measurement_id,
        measurement.unit,
        history
    );

    const indicator = createTrendIndicator(trend);

    if (indicator !== null) {
        valueContainer.appendChild(indicator);
    }

    valueCell.appendChild(valueContainer);

    // Relative observation age.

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

function render(readings: LatestReadings): void {

    sensorsElement.replaceChildren(
        ...readings.sensors.map(createSensorTable)
    );
}

async function refresh(): Promise<void> {

    try {
        const readings = await getLatestReadings();

        observationHistory.update(readings);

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
