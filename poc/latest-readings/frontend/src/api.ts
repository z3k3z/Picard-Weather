import type { LatestReadings } from "./models";

const SUPPORTED_SCHEMA_VERSION = "1.0";

export async function getLatestReadings(): Promise<LatestReadings> {
    const response = await fetch("/api/weather/latest", {
        cache: "no-store"
    });

    if (!response.ok) {
        throw new Error(
            `API request failed: ${response.status}`
        );
    }

    const data = await response.json();

    if (data?.schema_version !== SUPPORTED_SCHEMA_VERSION) {
        throw new Error(
            `Unsupported schema version: ${data?.schema_version}`
        );
    }

    return data as LatestReadings;
}
