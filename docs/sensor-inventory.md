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
