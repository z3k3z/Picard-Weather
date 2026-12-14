import type { Observation } from "./history";

export type Trend =
    | "stable"
    | "plateauing_up"
    | "plateauing_down"
    | "transitioning_up"
    | "transitioning_down"
    | "variable"
    | "insufficient_data"
    | "not_applicable";

interface TrendConfiguration {
    windowMinutes: number;
    stableRange: number;
    minimumObservations: number;
    minimumSpanMinutes: number;
    maximumAgeMinutes: number;
    directionalConsistency: number;
    plateauRatio: number;
}

const MINUTE_MS = 60 * 1000;

const TREND_CONFIGURATIONS: Record<
    string, TrendConfiguration
> = {
    "temperature:F": {
        windowMinutes: 10,
        stableRange: 0.5,
        minimumObservations: 6,
        minimumSpanMinutes: 3,
        maximumAgeMinutes: 3,
        directionalConsistency: 0.7,
        plateauRatio: 0.4
    },
    "humidity:%": {
        windowMinutes: 10,
        stableRange: 2,
        minimumObservations: 6,
        minimumSpanMinutes: 3,
        maximumAgeMinutes: 3,
        directionalConsistency: 0.7,
        plateauRatio: 0.4
    },
    "wind_speed:km/h": {
        windowMinutes: 5,
        stableRange: 1.609344,
        minimumObservations: 6,
        minimumSpanMinutes: 2,
        maximumAgeMinutes: 2,
        directionalConsistency: 0.7,
        plateauRatio: 0.4
    }
};

export function classifyTrend(
    measurementId: string,
    unit: string,
    history: readonly Observation[],
    now: number = Date.now()
): Trend {

    const config = TREND_CONFIGURATIONS[
        `${measurementId}:${unit}`
    ];

    if (!config) {
        return "not_applicable";
    }

    const cutoff =
        now - config.windowMinutes * MINUTE_MS;

    const observations = history.filter(
        observation =>
            observation.timestamp >= cutoff
            && observation.timestamp <= now
            && Number.isFinite(observation.value)
    );

    if (
        observations.length < config.minimumObservations
    ) {
        return "insufficient_data";
    }

    const first = observations[0];
    const last = observations.at(-1);

    if (!first || !last) {
        return "insufficient_data";
    }

    const span = last.timestamp - first.timestamp;
    const age = now - last.timestamp;

    if (
        span < config.minimumSpanMinutes * MINUTE_MS
        || age > config.maximumAgeMinutes * MINUTE_MS
    ) {
        return "insufficient_data";
    }

    // Evaluate the overall variation band.

    const values = observations.map(
        observation => observation.value
    );

    const range =
        Math.max(...values) - Math.min(...values);

    if (range <= config.stableRange) {
        return "stable";
    }

    // Evaluate directional consistency.

    const netChange = last.value - first.value;

    let totalMovement = 0;

    for (let i = 1; i < observations.length; i++) {

        const previous = observations[i - 1];
        const current = observations[i];

        if (previous && current) {
            totalMovement += Math.abs(
                current.value - previous.value
            );
        }
    }

    const consistency = totalMovement > 0
        ? Math.abs(netChange) / totalMovement
        : 0;

    if (
        consistency < config.directionalConsistency
    ) {
        return "variable";
    }

    const direction = netChange > 0 ? 1 : -1;

    // Compare rates over approximately equal time spans.

    const midpointTime = first.timestamp + span / 2;

    const midpoint = observations
        .slice(1, -1)
        .reduce<Observation | undefined>(
            (closest, observation) => {
                if (!closest) {
                    return observation;
                }

                return Math.abs(
                    observation.timestamp - midpointTime
                ) < Math.abs(
                    closest.timestamp - midpointTime
                )
                    ? observation
                    : closest;
            },
            undefined
        );

    if (!midpoint) {
        return "insufficient_data";
    }

    const earlyDuration =
        midpoint.timestamp - first.timestamp;

    const recentDuration =
        last.timestamp - midpoint.timestamp;

    if (earlyDuration <= 0 || recentDuration <= 0) {
        return "insufficient_data";
    }

    const earlyRate =
        (midpoint.value - first.value)
        / earlyDuration;

    const recentRate =
        (last.value - midpoint.value)
        / recentDuration;

    const plateauing =
        earlyRate * direction > 0
        && recentRate * direction >= 0
        && Math.abs(recentRate)
            <= Math.abs(earlyRate) * config.plateauRatio;

    if (plateauing) {
        return direction > 0
            ? "plateauing_up"
            : "plateauing_down";
    }

    return direction > 0
        ? "transitioning_up"
        : "transitioning_down";
}
