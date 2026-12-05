# Petlibro Local for Home Assistant

A native Home Assistant integration for the wired Petlibro Dockstream 2 Smart Fountain (PLWF106), using Home Assistant's MQTT integration.

## Supported devices

| Device | Model | Support |
| --- | --- | --- |
| Dockstream 2 Smart Fountain (wired) | PLWF106 | Currently supported; firmware 0.0.17 is the documented tested version. |

Other Dockstream fountains, cordless and RFID models, and Petlibro feeders are not supported at present. The integration may expand to additional Petlibro devices in future releases.

## Features

- Water level and estimated daily water consumption.
- Filter status and maintenance tracking.
- Pump, light, flow mode and light schedule controls.
- Device availability and diagnostic sensors.

The integration is intended for a fountain already connected to an authorized local MQTT setup. Configure Home Assistant's [MQTT integration](https://www.home-assistant.io/integrations/mqtt/) before adding Petlibro Local.

## Development

This repository is a development snapshot. Home Assistant version compatibility, device and firmware support, and release validation are still being established.

## Attribution

See [third-party-notices.md](third-party-notices.md) for third-party attribution and licensing.
