# AcuRite Iris Protocol Observations

Initial reception test: December 11, 2026

## Sensor Identity

- Logical identifier: WS02
- Decoded model: Acurite-5n1
- Transmitted identifier: 1534
- Channel: B
- Decoder protocol: 40
- Nominal frequency: 433.92 MHz

## Initial Reception Results

- Observation period: 206 seconds
- Decoded messages: 36
- Distinct transmission bursts: 12
- Redundant messages per burst: 3
- Transmission interval: Approximately 18-19 seconds
- Complete measurement refresh: Approximately 37-38 seconds
- Observed frequency: 433.931-433.945 MHz
- SNR range: 7.25-12.68 dB

## Message Type 56 (0x38)

- temperature_F
- humidity
- wind_avg_km_h
- battery_ok

## Message Type 49 (0x31)

- wind_avg_km_h
- wind_dir_deg
- rain_in
- battery_ok

## Processing Requirements

- Deduplicate redundant messages within a transmission burst.
- Accept any successfully received redundant copy.
- Maintain individual measurement timestamps.
- Merge partial observations without discarding prior values.
- Maintain logical sensor identity independently of RF identity.
- Preserve measurement units during ingestion.
- Separate raw rain counter values from calculated rainfall.
- Account for rain counter resets and rollover.
- Preserve reception quality metadata.

## Test Fixture

    fixtures/acurite-5n1-baseline.jsonl

The fixture contains recorded decoded JSON messages suitable
for hardware-independent application testing.

Raw RF sample recording remains a separate requirement.

## Pending Verification

- Confirm physical sensor identity against base station.
- Verify rain counter behavior.
- Establish long-term reception reliability.
