"""Test Orion Sleep integration setup, unload, and coordinator updates."""

from unittest.mock import AsyncMock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from orionsleep import (
    Device,
    DevicePermissions,
    DevicesResponse,
    DeviceState,
    DeviceZone,
    OrionSleepApiError,
    OrionSleepAuthError,
    OrionSleepConnectionError,
    OrionSleepRateLimitError,
    TemperatureRange,
)
from pytest_homeassistant.common import MockConfigEntry

from .conftest import DEVICE_ID, USER_ID, build_device_state, build_devices_response


@pytest.mark.usefixtures("mock_orionsleep_client")
async def test_setup_and_unload_entry(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test setting up and unloading a config entry populates coordinator data."""
    mock_config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    coordinator = mock_config_entry.runtime_data
    assert DEVICE_ID in coordinator.data.devices
    device_data = coordinator.data.devices[DEVICE_ID]
    assert device_data.device.name == "Bedroom"
    assert device_data.state.serial_number == "SN0012345"

    zone_a = device_data.zones["zone_a"]
    assert zone_a.user_id == USER_ID
    assert zone_a.on is True
    assert zone_a.target_temp == 20.0
    assert zone_a.current_temp == 21.5

    zone_b = device_data.zones["zone_b"]
    assert zone_b.user_id is None
    assert zone_b.on is False
    assert zone_b.target_temp == 22.0
    assert zone_b.current_temp == 22.0

    assert hass.states.get("climate.bedroom_right").state == "auto"  # type: ignore[union-attr]
    assert hass.states.get("climate.bedroom_left").state == "off"  # type: ignore[union-attr]
    assert hass.states.get("sensor.bedroom_right_temperature").state == "21.5"  # type: ignore[union-attr]
    assert hass.states.get("sensor.bedroom_left_temperature").state == "22.0"  # type: ignore[union-attr]

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_entry_auth_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test authentication error during setup triggers reauth."""
    mock_orionsleep_client.async_list_devices.side_effect = OrionSleepAuthError(
        "Unauthorized", status=401, code="unauthorized"
    )
    mock_config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1
    assert flows[0]["step_id"] == "reauth_confirm"


@pytest.mark.parametrize(
    "side_effect",
    [
        pytest.param(
            OrionSleepConnectionError("Connection failed"),
            id="connection_error",
        ),
        pytest.param(
            OrionSleepRateLimitError("Rate limited", status=429, retry_after=30.0),
            id="rate_limit",
        ),
    ],
)
async def test_setup_entry_retryable_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
    side_effect: Exception,
) -> None:
    """Test connection and rate limit errors put setup into SETUP_RETRY."""
    mock_orionsleep_client.async_list_devices.side_effect = side_effect
    mock_config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_optional_endpoints_do_not_break_devices(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test insights and sleep_configuration errors leave bed controls working."""
    mock_orionsleep_client.async_get_insights.side_effect = OrionSleepApiError(
        "Unavailable", status=503, code="unavailable"
    )
    mock_orionsleep_client.async_get_sleep_configuration.side_effect = (
        OrionSleepApiError("Forbidden", status=403, code="forbidden")
    )
    mock_config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    climate_state = hass.states.get("climate.bedroom_right")
    assert climate_state is not None
    assert climate_state.state == "auto"


async def test_device_without_live_state_is_skipped(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test a 404 on one unactivated device does not break other working beds."""
    base = build_devices_response()
    unactivated = Device(
        id="unactivated-device-id",
        serial_number="SN9999999",
        name="Guest",
        zones=[DeviceZone(id="zone_a")],
        temperature_range=TemperatureRange(min=10.0, max=45.0),
        permissions=DevicePermissions(role="owner", can={}),
    )
    mock_orionsleep_client.async_list_devices.return_value = DevicesResponse(
        devices=[*base.devices, unactivated],
        shared_with=[],
        user_id=USER_ID,
    )

    async def _device_state(device_id: str) -> DeviceState:
        if device_id == unactivated.id:
            raise OrionSleepApiError("Not found", status=404, code="not_found")
        return build_device_state()

    mock_orionsleep_client.async_get_device_state.side_effect = _device_state
    mock_config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert DEVICE_ID in mock_config_entry.runtime_data.data.devices
    assert unactivated.id not in mock_config_entry.runtime_data.data.devices


async def test_insights_refresh_is_throttled(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test consecutive refreshes reuse cached insights within the interval."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_orionsleep_client.async_get_insights.await_count == 1
    await mock_config_entry.runtime_data.async_refresh()
    assert mock_orionsleep_client.async_get_insights.await_count == 1
    assert mock_config_entry.runtime_data.data.latest_insights is not None
