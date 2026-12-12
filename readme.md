# Petlibro Local for Home Assistant

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/petlibro_local/brand/dark_logo@2x.png">
  <img src="custom_components/petlibro_local/brand/logo@2x.png" width="256" alt="Petlibro">
</picture>

A native Home Assistant integration for the wired Petlibro Dockstream 2 Smart Fountain (PLWF106), using Home Assistant's MQTT integration.

An independent community integration, not affiliated with Petlibro.

> **Early release:** The original integration has been tested on a physical PLWF106. Subsequent improvements are covered by automated tests on Home Assistant 2026.11.0 and 2026.12.0; full hardware regression testing is ongoing.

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

Home Assistant 2026.11.0 or newer is required.

### Manual installation

1. Download the source archive from the [latest release](https://github.com/ryanep/ha-petlibro-local/releases/latest) and copy its `custom_components/petlibro_local` directory into the `custom_components` directory of your Home Assistant configuration.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Petlibro Local**.
4. Enter the fountain name and its existing MQTT identifier.

| Setting | Description |
| --- | --- |
| Name | Label for the fountain in Home Assistant. |
| MQTT topic identifier | Identifier of your existing authorized MQTT device. |

Initial configuration checks the broker connection and waits up to 60 seconds for a live water reading. If no reading arrives, check that the fountain is connected and reporting and that the identifier is correct, then retry. Previously configured fountains can load when the broker is connected even if the device is temporarily offline; their live entities remain unavailable until telemetry returns.

To change the fountain name, select **Reconfigure** from its integration entry menu. This retains the existing entity IDs and settings. Each entry represents one fountain; add a separate entry for another fountain. Broker settings and credentials are managed by Home Assistant's MQTT integration.

## Entities

| Area | Entities and controls |
| --- | --- |
| Reservoir | Water percentage, water weight, estimated water volume, low water, low-water threshold, calibrate empty, calibrate full, reset calibration |
| Drinking | Water consumed today, water consumed yesterday, last drink, drinking history (disabled by default) |
| Maintenance | Filter replacement date, days remaining, filter due, filter lifespan, reset filter life, cleaning interval, cleaning due, mark as cleaned, last cleaned |
| Flow | Pump, flow mode, flow on duration, flow off interval |
| Lighting | Light, filter indicator, light schedule, light start and end |
| Diagnostics | Refresh state, firmware, hardware, last event, Wi-Fi signal (disabled by default) |

The device page groups configuration controls and diagnostic entities separately from everyday measurements and controls. Firmware and hardware versions appear in the device information when reported by the fountain.

## Maintenance

- **Filter lifespan:** defaults to 30 days. Changing it determines the interval used the next time you reset filter life.
- **Cleaning interval:** defaults to seven days. Press **Mark as cleaned** after cleaning the fountain by hand. The **Cleaning due** sensor becomes active when the configured time elapses. Before the first recorded cleaning, its state is unknown. This reminder does not operate the pump or start a cleaning cycle.

Use Home Assistant notifications or automations to remind you when a maintenance sensor becomes active.

## Reservoir calibration

If the reported water level is inaccurate, use the optional local calibration buttons in the fountain's **Configuration** section:

1. Empty the tank and refit it to the base on a flat, stable surface.
2. Wait for the **Water weight** reading to settle and press **Calibrate empty**.
3. Fill the tank to the maximum line, refit it in the same position, and wait for the new weight reading.
4. Press **Calibrate full**.

Both references must be captured from recent, valid readings, and the full reference must be higher than the empty reference. After both are recorded, Home Assistant maps them to 0–100% and an estimated 0–3,000 mL. The **Low water** sensor compares the corrected volume (approximately one gram per millilitre) with the configured low-water threshold.

The raw **Water weight** sensor and existing consumption estimates continue to use reported measurements. Calibration is stored locally across restarts and does not change the fountain's internal calibration, pump protection or physical water level.

Press **Reset calibration** to return to the original readings. Pressing **Calibrate empty** again starts a new two-point calibration.

## Automation example

Notify yourself when the fountain is due for cleaning. Replace the entity ID with your own if it differs. This example creates a persistent Home Assistant notification.

```yaml
alias: Fountain cleaning reminder
triggers:
  - trigger: state
    entity_id: binary_sensor.fountain_cleaning_due
    to: "on"
actions:
  - action: persistent_notification.create
    data:
      title: Fountain maintenance
      message: Clean the fountain and press Mark as cleaned afterwards.
mode: single
```

You can use the same pattern with the **Low water** or **Filter due** binary sensor. Consumption sensors can also be added to a dashboard to compare estimated drinking totals over time.

## Consumption and availability

Drinking events are estimates inferred from weight changes. Handling, refilling and other changes can affect their accuracy. Yesterday's consumption is unknown if the previous day's total was not recorded. The integration retains the latest 100 estimated drinking events across restarts; enable the disabled-by-default **Drinking history** sensor to view them in its `events` attribute.

Estimated water volume uses approximately one millilitre per gram of reported water weight. It is not a separate physical measurement.

Measurements update as new MQTT telemetry arrives; the reporting frequency is determined by the fountain. The **Refresh state** button requests updated information. Availability and calendar-day rollover are checked every 30 seconds. Live entities become unavailable if MQTT disconnects or no telemetry has arrived for three minutes, with timeout detection on the next availability check. Local maintenance reminders remain available while the integration is loaded. Check the fountain's actual water level and operation independently of the integration.

## Known limitations

- Only the wired PLWF106 model is supported; automatic device discovery is not implemented.
- An existing authorized local MQTT connection is required. The integration does not configure the fountain's network connection.
- Consumption values are estimates rather than direct measurements of a pet's drinking.
- No historical consumption is available from before the integration started recording.
- Automated tests use simulated data; full hardware regression testing of recent changes is ongoing.

## Troubleshooting and removal

| Symptom | What to check |
| --- | --- |
| Setup keeps retrying | Confirm Home Assistant's MQTT integration is connected. Retry after the broker is available. |
| No live water reading during setup | Check the fountain is powered on and reporting normally, and confirm the configured identifier. |
| Live entities are unavailable | Check MQTT connectivity and the fountain's connection. Entities recover automatically when valid telemetry returns. |
| Cleaning due is unknown | Press **Mark as cleaned** after the next manual cleaning. |
| Yesterday's consumption is unknown | Wait until a full calendar-day rollover has been recorded. |
| Drinking history or Wi-Fi signal is missing | Enable the corresponding entity in the device's entity list. |

Review Home Assistant logs for availability transitions. Download diagnostics from the integration entry menu for a summary of availability and telemetry status without private device identifiers or raw telemetry.

Remove an individual fountain entry from **Settings → Devices & services**. To uninstall the integration entirely, remove all Petlibro Local entries, delete its component directory if manually installed, and restart Home Assistant.

## Development

This integration is under active development. Home Assistant version compatibility, device and firmware support, and hardware regression testing continue to be evaluated.

The automated suite runs against Home Assistant 2026.11.0 and the latest stable release, using synthetic data and no physical device. To run the checks locally with Python 3.14:

```sh
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements-test.txt
python -m mypy
python -m coverage run -m pytest
python -m coverage report
```

See [contributing.md](contributing.md) for contribution and bug-reporting guidance, and [security.md](security.md) for reporting security or privacy concerns.

### Quality and ongoing validation

The integration follows the [Home Assistant integration quality scale](https://contributors.home-assistant.io/core/quality-scale/) as development guidance. Custom integrations cannot receive an official tier rating.

| Platinum requirement | Assessment |
| --- | --- |
| Asynchronous dependencies | Not applicable to external dependencies; uses Home Assistant's asynchronous MQTT integration directly, with no additional package dependencies. |
| Inject a web session | Not applicable; the integration does not use an HTTP client. |
| Strict typing | Typed config entries and strict mypy checks in `pyproject.toml` and CI. |

Outstanding quality improvements and validation:

- [x] Reach more than 95% test coverage in every integration module.
- [ ] Verify normal installation, reconnect and reload behavior on a physical PLWF106 with an authorized local MQTT connection.
- [ ] Confirm reservoir readings, consumption persistence, maintenance reminders and supported controls against the physical device.
- [ ] Confirm diagnostics do not expose sensitive data from an actual installation.
- [ ] Resolve the outstanding quality-scale discovery assessment.
- [ ] Confirm the minimum Home Assistant version, supported firmware and known limitations against the physical-device results.
- [ ] Run the CI matrix and HACS validation when the repository is eligible.

## Attribution

See [third-party-notices.md](third-party-notices.md) for third-party attribution and licensing.

Licensed under [Apache-2.0](license).
