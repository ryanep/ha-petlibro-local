# Contributing

Petlibro Local is currently a development preview for the wired Dockstream 2 Smart Fountain (PLWF106). Contributions, bug reports and results from physical-device testing are welcome.

## Reporting bugs

Open a GitHub issue with:

- Home Assistant version and the integration commit or version.
- Fountain model and firmware version, if known.
- A description of the expected and actual behavior.
- Steps to reproduce the problem using normal Home Assistant features.
- Relevant sanitized logs or integration diagnostics.

Review attachments before posting. Remove credentials, device identifiers, network addresses, account information and private consumption history. Use the [security reporting guidance](security.md) for security-sensitive reports.

## Submitting changes

- Discuss substantial changes in an issue first.
- Keep pull requests focused and preserve existing entity IDs and configuration entries.
- Support Home Assistant 2026.11.0 and newer.
- Include tests for changed behavior using synthetic data and mocked device communication.
- Run the checks in the [development instructions](readme.md#development).
- Document user-visible changes, compatibility limitations and any physical-device testing performed.

Contributions are licensed under the project's [Apache-2.0 license](license). Include applicable attribution for third-party material.
