# Weather Sensor Inventory

## WS01 - La Crosse TX40U-IT

- Status: Retired; potential future integration
- Frequency: 915 MHz
- Measurements: Temperature
- Decoder compatibility: Unverified
- Integration: Deferred

## WS02 - AcuRite Iris (5-in-1)

- Status: Active
- Frequency: 433.92 MHz (verified)
- Exact model: TBD
- Measurements:
  - Temperature
  - Relative humidity
  - Wind speed
  - Wind direction
  - Rainfall
  - Battery status
- RF protocol: AcuRite 5-in-1 (verified)
- Decoder: rtl_433
- Transmitted sensor identifier: 1534, channel B
- Transmission interval: Approximately 18-19 seconds
- Integration: Initial proof of concept

## Architectural Requirements

- Support multiple manufacturers and protocols.
- Support multiple RF frequency bands.
- Maintain logical sensor identities independently of
  transmitted identifiers.
- Permit additional sensors without redesigning the
  application pipeline.
- Additional RF receivers may be required for simultaneous
  collection across widely separated frequency bands.

## WS04 - Greenhouse Temperature/Humidity

Status: Operational; reception reliability under evaluation.
Integration date: December 14, 2026.

### Identification

| Attribute | Value |
|---|---|
| Internal identifier | WS04 |
| Location | Greenhouse |
| Manufacturer | AcuRite |
| RF model | Acurite-Tower |
| RF identifier | 10392 |
| RF channel | C |
| Decoder protocol | 40 |
| Nominal frequency | 433.92 MHz |
| Observed frequency | 433.924-433.929 MHz |
| Modulation | ASK |
| Message integrity | CHECKSUM |
| Inferred transmission interval | 16 seconds |
| Observed decoded records per burst | 1-3 |

### Measurement Payload

| Raw field | Measurement | Raw unit |
|---|---|---|
| temperature_C | Temperature | Celsius |
| humidity | Relative humidity | Percent |
| battery_ok | Battery status | Boolean-compatible integer |

The latest-readings provider normalizes temperature to
Fahrenheit and battery status to a boolean.

Raw acquisition records remain unchanged.

### Preliminary Reception Assessment

Observation window: December 14, 2026,
16:02:37-16:10:21 UTC.

- Expected transmission bursts: 30.
- Received transmission bursts: 18.
- Estimated burst reception rate: 60%.
- Mean interval between received bursts: 27.3 seconds.
- Longest observed interval: 64 seconds.
- Observed RSSI range: -11.957 to -8.205.
- Observed SNR range: 6.627 to 12.626 dB.

Expected transmission counts assume a consistent
16-second transmission interval.

Reception is intermittent but sufficient for preliminary
greenhouse monitoring.

These results are not a long-term RF reliability baseline.

### Integration

WS04 is supported by the existing production acquisition
service without configuration changes.

The sensor is registered in the latest-readings POC and
displayed through API schema 1.0.

### Outstanding Work

- Long-term reception reliability characterization.
- Distribution of observation gaps.
- Daytime versus nighttime reception comparison.
- Signal quality variation.
- Per-sensor freshness and availability monitoring.
- Confirmation of physical product model number.
