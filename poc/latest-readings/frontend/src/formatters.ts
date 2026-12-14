import type { Measurement } from "./models";

const MEASUREMENT_LABELS: Record<string, string> = {
    temperature: "Temperature",
    humidity: "Relative humidity",
    wind_speed: "Wind speed",
    wind_direction: "Wind direction",
    rain_counter: "Rain counter",
    battery_ok: "Battery"
};

export function formatLabel(measurementId: string): string {
    return MEASUREMENT_LABELS[measurementId]
        ?? measurementId.replace(/_/g, " ")
            .replace(/^./, c => c.toUpperCase());
}

export function formatTimestamp(
    timestamp: string | null
): string {
    return timestamp
        ? new Date(timestamp).toLocaleString()
        : "—";
}

function formatDirection(degrees: number): string {
    const directions = [
        "N", "NNE", "NE", "ENE",
        "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW",
        "W", "WNW", "NW", "NNW"
    ];

    const normalized = ((degrees % 360) + 360) % 360;
    const index = Math.round(normalized / 22.5) % 16;
    const direction = directions[index] ?? "";

    return `${direction} (${degrees.toFixed(1)}°)`;
}

export function formatValue(
    measurement: Measurement
): string {
    const { measurement_id, value, unit } = measurement;

    if (value === null) {
        return "Unavailable";
    }

    if (
        measurement_id === "battery_ok"
        && typeof value === "boolean"
    ) {
        return value ? "OK" : "Low";
    }

    if (typeof value === "boolean") {
        return value ? "Yes" : "No";
    }

    if (typeof value === "number") {

        switch (measurement_id) {

            case "temperature":
                return `${value.toFixed(1)} °${unit}`;

            case "humidity":
                return `${value.toFixed(0)} ${unit}`;

            case "wind_speed":
                if (unit === "km/h") {
                    return `${(value / 1.609344).toFixed(1)} mph`;
                }
                break;

            case "wind_direction":
                if (unit === "deg") {
                    return formatDirection(value);
                }
                break;

            case "rain_counter":
                return `${value.toFixed(2)} ${unit}`;
        }
    }

    return unit
        ? `${value} ${unit}`
        : String(value);
}
