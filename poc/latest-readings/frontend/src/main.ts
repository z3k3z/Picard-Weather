import "./style.css";

import { getLatestReadings } from "./api";
import type { LatestReadings, Measurement } from "./models";

const REFRESH_INTERVAL_MS = 15000;

function requireElement(id: string): HTMLElement {
    const element = document.getElementById(id);

    if (!element) {
        throw new Error(`Missing element: ${id}`);
    }

    return element;
}

const readingsElement = requireElement("readings");
const sensorElement = requireElement("sensor-name");
const statusElement = requireElement("status");

function formatTimestamp(timestamp: string): string {
    return new Date(timestamp).toLocaleString();
}

function formatDirection(degrees: number): string {
    const directions = [
        "N", "NNE", "NE", "ENE",
        "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW",
        "W", "WNW", "NW", "NNW"
    ];

    const index = Math.round(degrees / 22.5) % 16;
    const direction = directions[index] ?? "";

    return `${direction} (${degrees.toFixed(1)}°)`;
}

function createRow<T>(
    label: string,
    measurement: Measurement<T> | null,
    formatter: (value: T) => string
): HTMLTableRowElement {

    const row = document.createElement("tr");

    const labelCell = row.insertCell();
    const valueCell = row.insertCell();
    const timeCell = row.insertCell();

    labelCell.textContent = label;

    valueCell.textContent = measurement
        ? formatter(measurement.value)
        : "Unavailable";

    timeCell.textContent = measurement
        ? formatTimestamp(measurement.observed_at)
        : "—";

    return row;
}

function render(readings: LatestReadings): void {
    sensorElement.textContent =
        `${readings.sensor_name} · ${readings.sensor_id}`;

    readingsElement.replaceChildren(
        createRow(
            "Temperature",
            readings.temperature,
            value => `${value.toFixed(1)} °F`
        ),
        createRow(
            "Relative humidity",
            readings.humidity,
            value => `${value.toFixed(0)} %`
        ),
        createRow(
            "Wind speed",
            readings.wind_speed,
            value => `${(value / 1.609344).toFixed(1)} mph`
        ),
        createRow(
            "Wind direction",
            readings.wind_direction,
            formatDirection
        ),
        createRow(
            "Rain counter",
            readings.rain_counter,
            value => `${value.toFixed(2)} in`
        ),
        createRow(
            "Battery",
            readings.battery_ok,
            value => value ? "OK" : "Low"
        )
    );
}

async function refresh(): Promise<void> {
    try {
        const readings = await getLatestReadings();

        render(readings);

        statusElement.textContent =
            `Last refreshed: ${new Date().toLocaleString()}`;

    } catch (error) {
        statusElement.textContent =
            `Unable to refresh readings: ${String(error)}`;

    } finally {
        window.setTimeout(refresh, REFRESH_INTERVAL_MS);
    }
}

void refresh();
