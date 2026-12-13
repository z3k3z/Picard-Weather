import type { LatestReadings } from "./models";

export async function getLatestReadings(): Promise<LatestReadings> {
    const response = await fetch("/api/weather/latest", {
        cache: "no-store"
    });

    if (!response.ok) {
        throw new Error(`API request failed: ${response.status}`);
    }

    return await response.json() as LatestReadings;
}
