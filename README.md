# Orion Sleep for Home Assistant

Home Assistant custom integration for [Orion Sleep](https://orionsleep.com/) smart beds.

## Features

- **Zone climate control:** Power, target temperature, measured temperature, and cooling thermal relief preset.
- **Bed controls:** Quiet mode switch and LED brightness slider (`0–100%`).
- **Account & sleep data:** Away mode switch, away return date, daily sleep score/rating, and active sleep session status.
- **Diagnostics:** Connectivity, water level alert, water status, and thermal relief end time.

## Install & Configure

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=EUdds&repository=ha-orionsleep&category=integration)

1. Install **Orion Sleep** via the Marketplace badge above (or copy `custom_components/orionsleep` into your HA `custom_components/` folder and restart).
2. Generate a personal API key (`os_...`) at [docs.orionsleep.com/api-keys](https://docs.orionsleep.com/api-keys).
3. Start setup and enter your API key:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=orionsleep)

## Usage

- **Zones:** Dual-zone beds appear as **Right** (`zone_a`) and **Left** (`zone_b`), matching the Orion app viewed from the foot of the bed. Single-zone beds use the bed name directly.
- **Thermal relief:** Select the **Thermal relief** preset on a zone's climate entity to start max cooling, or **None** to cancel.
- **Account entities:** Away mode and sleep insights live under the **Orion Sleep Account** service device.
