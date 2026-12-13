export interface Measurement<T> {
    value: T;
    unit: string;
    observed_at: string;
}

export interface LatestReadings {
    sensor_id: string;
    sensor_name: string;

    temperature: Measurement<number> | null;
    humidity: Measurement<number> | null;
    wind_speed: Measurement<number> | null;
    wind_direction: Measurement<number> | null;
    rain_counter: Measurement<number> | null;
    battery_ok: Measurement<boolean> | null;
}
