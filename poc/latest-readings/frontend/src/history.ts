import type { LatestReadings } from "./models";

export interface Observation {
    timestamp: number;
    value: number;
}

const HISTORY_WINDOW_MS = 30 * 60 * 1000;
const MAX_OBSERVATIONS = 120;

export class ObservationHistory {

    private readonly histories = new Map<
        string,
        Map<string, Observation[]>
    >();

    update(readings: LatestReadings): void {

        const cutoff = Date.now() - HISTORY_WINDOW_MS;

        this.prune(cutoff);

        for (const sensor of readings.sensors) {

            let sensorHistory = this.histories.get(
                sensor.sensor_id
            );

            if (!sensorHistory) {
                sensorHistory = new Map();
                this.histories.set(
                    sensor.sensor_id,
                    sensorHistory
                );
            }

            for (const measurement of sensor.measurements) {

                if (
                    typeof measurement.value !== "number"
                    || !Number.isFinite(measurement.value)
                    || measurement.observed_at === null
                ) {
                    continue;
                }

                const timestamp = Date.parse(
                    measurement.observed_at
                );

                if (
                    !Number.isFinite(timestamp)
                    || timestamp < cutoff
                    || timestamp > Date.now()
                ) {
                    continue;
                }

                let history = sensorHistory.get(
                    measurement.measurement_id
                );

                if (!history) {
                    history = [];
                    sensorHistory.set(
                        measurement.measurement_id,
                        history
                    );
                }

                const latest = history.at(-1);

                if (
                    latest
                    && timestamp <= latest.timestamp
                ) {
                    continue;
                }

                history.push({
                    timestamp,
                    value: measurement.value
                });

                if (history.length > MAX_OBSERVATIONS) {
                    history.splice(
                        0,
                        history.length - MAX_OBSERVATIONS
                    );
                }
            }
        }
    }

    get(
        sensorId: string,
        measurementId: string
    ): readonly Observation[] {

        const cutoff = Date.now() - HISTORY_WINDOW_MS;

        const history = this.histories
            .get(sensorId)
            ?.get(measurementId);

        return history
            ? history.filter(
                observation => observation.timestamp >= cutoff
            )
            : [];
    }

    private prune(cutoff: number): void {

        for (const [sensorId, sensorHistory] of this.histories) {

            for (const [measurementId, history] of sensorHistory) {

                const retained = history.filter(
                    observation => observation.timestamp >= cutoff
                );

                if (retained.length === 0) {
                    sensorHistory.delete(measurementId);
                } else {
                    sensorHistory.set(
                        measurementId,
                        retained
                    );
                }
            }

            if (sensorHistory.size === 0) {
                this.histories.delete(sensorId);
            }
        }
    }
}
