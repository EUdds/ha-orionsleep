# Orion Sleep for Home Assistant

Custom integration for [Orion Sleep](https://orionsleep.com/) smart beds in Home Assistant.

## Features

- **Climate (per zone):** Turn each zone on/off, set target temperature within the bed's supported range, monitor measured temperature, and trigger/cancel cooling thermal relief via preset mode. Dual-zone beds are labeled **Right** (`zone_a`) and **Left** (`zone_b`) to match the Orion app; single-zone beds use the device name directly.
- **Sensors:** Measured zone temperature, cooling thermal relief end timestamp, diagnostic water status, daily sleep score and rating, and away return date.
- **Binary sensors:** Device connectivity, water level alert, active cooling thermal relief per zone, and active sleep session.
- **Controls:** Quiet mode switch, LED brightness slider (`0–100%`), and account away mode switch.
- **Reauthentication:** Prompts for a new API key if your token expires or is revoked.

## Installation

### Home Assistant Marketplace

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=EUdds&repository=ha-orionsleep&category=integration)

1. Click the badge above (or open **Marketplace → Add from link** and enter `https://github.com/EUdds/ha-orionsleep`).
2. Install **Orion Sleep**.
3. Set up the integration under **Settings → Devices & services → Add integration → Orion Sleep**, or click below:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=orionsleep)

### Manual installation

1. Copy `custom_components/orionsleep` into your Home Assistant configuration's `custom_components/` directory.
2. Restart Home Assistant.
3. Add **Orion Sleep** under **Settings → Devices & services**.

## Configuration

Generate a personal Orion Sleep API key (`os_...`) from [docs.orionsleep.com/api-keys](https://docs.orionsleep.com/api-keys) and enter it during setup.

## Development

```bash
uv venv --python 3.14
uv pip install --python .venv orionsleep==0.1.0 pytest-homeassistant ruff mypy
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/mypy custom_components tests
```
