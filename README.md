cat > weather/README.md <<'EOF'
# Picard Weather

Local RF weather sensor collection, processing, storage,
and web-based visualization.

## Objectives

- Receive RF transmissions from existing weather sensors.
- Support multiple sensor manufacturers and protocols.
- Collect and retain timestamped weather measurements.
- Provide current conditions and historical data through
  a locally hosted web interface.
- Operate independently of external cloud services.

## Development

- VS Code Remote SSH from Godzilla to Picard.
- Python with a project-local virtual environment.
- Git source control within the Picard repository.
- Independent development and production environments.
- Recorded RF and decoded message replay for offline testing.

## Hardware

- Nooelec NESDR SMArt v5 USB SDR receiver.
- Exclusive RF hardware ownership between development
  and production.

## Deployment

Production artifacts are deployed outside the development
repository. Production services operate independently
of the development working tree.
EOF