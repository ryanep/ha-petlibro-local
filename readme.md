# Petlibro Local for Home Assistant

![Petlibro Local](custom_components/petlibro_local/brand/icon.png)

A native Home Assistant integration for the wired Petlibro Dockstream 2 Smart Fountain (PLWF106), using Home Assistant's MQTT integration.

An independent community integration, not affiliated with Petlibro.

## Supported devices

| Device | Model | Support |
| --- | --- | --- |
| Dockstream 2 Smart Fountain (wired) | PLWF106 | Currently supported; firmware 0.0.17 is the documented tested version. |

Other Dockstream fountains, cordless and RFID models, and Petlibro feeders are not supported at present. The integration may expand to additional Petlibro devices in future releases.

## Features

- Water level and estimated daily water consumption.
- Estimated water volume, today's and yesterday's consumption, and last drink.
- Filter status, configurable filter lifespan and cleaning reminders.
- Pump, light, flow mode and light schedule controls.
- Device availability, diagnostic sensors and downloadable diagnostics.

## Installation and setup

The integration is intended for a fountain already connected to an authorized local MQTT setup. Configure Home Assistant's [MQTT integration](https://www.home-assistant.io/integrations/mqtt/) with authentication and appropriate client permissions before adding Petlibro Local.

For development, copy the `custom_components/petlibro_local` directory into your Home Assistant configuration directory, restart Home Assistant, and open **Settings → Devices & services → Add integration → Petlibro Local**.

| Setting | Description |
| --- | --- |
| Name | Label for the fountain in Home Assistant. |
| MQTT topic identifier | Identifier of your existing authorized MQTT device. |

Initial configuration checks the broker connection and waits up to 60 seconds for a live water reading. If no reading arrives, check that the fountain is connected and reporting and that the identifier is correct, then retry. Previously configured fountains can load when the broker is connected even if the device is temporarily offline; their live entities remain unavailable until telemetry returns.

## Maintenance

- **Filter lifespan:** defaults to 30 days. Changing it determines the interval used the next time you reset filter life.
- **Cleaning interval:** defaults to seven days. Press **Mark as cleaned** after cleaning the fountain by hand. The **Cleaning due** sensor becomes active when the configured time elapses. Before the first recorded cleaning, its state is unknown. This reminder does not operate the pump or start a cleaning cycle.

Use Home Assistant notifications or automations to remind you when a maintenance sensor becomes active.

## Consumption and availability

Drinking events are estimates inferred from weight changes. Handling, refilling and other changes can affect their accuracy. Yesterday's consumption is unknown if the previous day's total was not recorded. The integration retains the latest 100 estimated drinking events across restarts; enable the disabled-by-default **Drinking history** sensor to view them in its `events` attribute.

Estimated water volume uses approximately one millilitre per gram of reported water weight. It is not a separate physical measurement.

Live entities become unavailable if MQTT disconnects or telemetry is stale. Local maintenance reminders remain available while the integration is loaded. Check the fountain's actual water level and operation independently of the integration.

## Troubleshooting and removal

Verify MQTT is connected and the configured device is reporting telemetry. If the integration is loaded but the device is unavailable, avoid relying on old sensor values. Download diagnostics from the integration entry menu for a summary of availability and telemetry status without private device identifiers or raw telemetry.

Remove the integration from **Settings → Devices & services** and remove its component directory if manually installed.

## Development

This repository is a development snapshot. Home Assistant version compatibility, device and firmware support, and release validation are still being established.

The automated suite runs against Home Assistant 2026.11.0 and the latest stable release, using synthetic data and no physical device. To run the checks locally with Python 3.14:

```sh
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements-test.txt
python -m mypy
python -m coverage run -m pytest
python -m coverage report
```

## Attribution

See [third-party-notices.md](third-party-notices.md) for third-party attribution and licensing.

Licensed under [Apache-2.0](license).
