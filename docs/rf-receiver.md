# RF Receiver Configuration

## Hardware

- Host: Picard
- Receiver: Nooelec NESDR SMArt v5
- Serial number: 91871537
- USB vendor/product: 0bda:2838
- Tuner: Rafael Micro R820T
- USB interface: USB 2.0
- Supported gain range: 0-49.6 dB

## System Dependencies

Install the Debian packages:

    sudo apt install rtl-sdr rtl-433

Validated rtl_433 version: 25.02
Debian package version: 25.02-1+deb13u1

## Kernel Configuration

Prevent the DVB kernel driver from claiming the receiver.

File: /etc/modprobe.d/picard-rtlsdr.conf

    blacklist dvb_usb_rtl28xxu

Disconnect the receiver before unloading the driver:

    sudo modprobe -r dvb_usb_rtl28xxu

## Device Permissions

Package-provided udev rules:

    /usr/lib/udev/rules.d/60-librtlsdr0.rules

Expected USB device ownership and permissions:

    root:plugdev
    0660

The development user is a member of plugdev.
The future production service account will require
appropriate hardware access permissions.

Reload rules and reconnect the receiver:

    sudo udevadm control --reload-rules

## Hardware Validation

    lsusb
    lsusb -t
    rtl_test -s 2048000

Validated December 11, 2026:

- USB recognition successful.
- DVB kernel driver detached.
- Unprivileged hardware access successful.
- USB sample streaming successful.
- No sample losses reported during the initial test.

## Live Reception

    rtl_433 -f 433.92M -R 40 -M level -F json

Validated reception of AcuRite Iris transmissions.

- Decoder: Protocol 40
- Sample rate: 250000 samples/sec
- Receiver gain: Default
- Modulation: ASK

## Known Observations

- R82XX PLL not locked warning during initialization.
- Warning did not prevent successful reception.
- Long-term reception reliability remains untested.
- Configuration persistence across reboot remains untested.
- Antenna placement and gain optimization deferred.

## Operational Constraints

Development and production RF hardware access must
be mutually exclusive.

RF ownership management is pending implementation.
