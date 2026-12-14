export type MeasurementValue =
    boolean | number | string | null;

export interface Measurement {
    measurement_id: string;
    value: MeasurementValue;
    unit: string;
    observed_at: string | null;
}

export interface SensorReadings {
    sensor_id: string;
    sensor_name: string;
    measurements: Measurement[];
}

export interface LatestReadings {
    schema_version: "1.0";
    sensors: SensorReadings[];
}
