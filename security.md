# Security policy

Petlibro Local is an independent community integration in early development. Security fixes are intended for the latest release; there is no guaranteed release-maintenance schedule.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting feature under the repository's **Security** tab if available. Otherwise, contact the maintainer listed on the repository to arrange a private conversation.

Do not post credentials, private device information, or sensitive vulnerability details in a public issue. Include the affected integration version or commit, Home Assistant version, a description of the impact, and sanitized supporting information.

## Installation security

Use an authorized local MQTT configuration, authenticated clients and appropriate broker permissions. Follow the [Home Assistant MQTT documentation](https://www.home-assistant.io/integrations/mqtt/) for broker setup and credential management.
