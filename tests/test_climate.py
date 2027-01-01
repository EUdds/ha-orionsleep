"""Test Orion Sleep climate entities."""

from unittest.mock import AsyncMock

import pytest
from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ATTR_PRESET_MODE,
    PRESET_NONE,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
    HVACMode,
)
from homeassistant.components.climate import (
    DOMAIN as CLIMATE_DOMAIN,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from orionsleep import (
    Device,
    DevicePermissions,
    DevicesResponse,
    DeviceState,
    DeviceStatus,
    DeviceZone,
    OrionSleepConnectionError,
    TemperatureRange,
    ThermalReliefState,
    ThermalReliefType,
    UserRef,
    ZoneMeasuredStatus,
    ZoneState,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.orionsleep.climate import PRESET_THERMAL_RELIEF

from .conftest import DEVICE_ID, USER_ID

ZONE_RIGHT_ENTITY_ID = "climate.bedroom_right"


async def test_climate_set_hvac_mode_and_temperature(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test setting HVAC mode and target temperature."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    right_state = hass.states.get(ZONE_RIGHT_ENTITY_ID)
    left_state = hass.states.get("climate.bedroom_left")
    assert right_state is not None
    assert left_state is not None
    assert right_state.attributes["preset_mode"] == PRESET_THERMAL_RELIEF
    assert left_state.attributes["preset_mode"] == PRESET_NONE

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_HVAC_MODE,
        {ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID, ATTR_HVAC_MODE: HVACMode.OFF},
        blocking=True,
    )
    mock_orionsleep_client.async_set_zone.assert_awaited_once_with(
        DEVICE_ID, "zone_a", temp=None, on=False
    )

    mock_orionsleep_client.async_set_zone.reset_mock()
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {
            ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID,
            ATTR_TEMPERATURE: 19.0,
            ATTR_HVAC_MODE: HVACMode.AUTO,
        },
        blocking=True,
    )
    mock_orionsleep_client.async_set_zone.assert_awaited_once_with(
        DEVICE_ID, "zone_a", temp=19.0, on=True
    )

    mock_orionsleep_client.async_set_zone.side_effect = OrionSleepConnectionError(
        "Network error"
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID, ATTR_TEMPERATURE: 21.0},
            blocking=True,
        )


async def test_climate_start_thermal_relief(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test starting thermal relief via preset mode."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_PRESET_MODE,
        {ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID, ATTR_PRESET_MODE: PRESET_THERMAL_RELIEF},
        blocking=True,
    )
    mock_orionsleep_client.async_start_thermal_relief.assert_awaited_once_with(
        DEVICE_ID, ThermalReliefType.COOL, ["zone_a"]
    )


async def test_climate_cancel_thermal_relief(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test cancelling thermal relief via PRESET_NONE."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_PRESET_MODE,
        {ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID, ATTR_PRESET_MODE: PRESET_NONE},
        blocking=True,
    )
    mock_orionsleep_client.async_cancel_thermal_relief.assert_awaited_once_with(
        DEVICE_ID, zones=["zone_a"]
    )


async def test_climate_preset_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test API errors during thermal relief raise HomeAssistantError."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    mock_orionsleep_client.async_start_thermal_relief.side_effect = (
        OrionSleepConnectionError("Network error")
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_PRESET_MODE,
            {
                ATTR_ENTITY_ID: ZONE_RIGHT_ENTITY_ID,
                ATTR_PRESET_MODE: PRESET_THERMAL_RELIEF,
            },
            blocking=True,
        )


async def test_single_zone_bed_naming(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test single-zone beds omit side labels in climate and sensor names."""
    mock_orionsleep_client.async_list_devices.return_value = DevicesResponse(
        devices=[
            Device(
                id=DEVICE_ID,
                serial_number="SN0012345",
                name="Bedroom",
                zones=[DeviceZone(id="zone_a", user=UserRef(id=USER_ID))],
                temperature_range=TemperatureRange(min=10.0, max=45.0),
                permissions=DevicePermissions(role="owner", can={}),
            )
        ],
        shared_with=[],
        user_id=USER_ID,
    )
    mock_orionsleep_client.async_get_device_state.return_value = DeviceState(
        serial_number="SN0012345",
        zones=[ZoneState(id="zone_a", temp=20.0, on=True)],
        status=DeviceStatus(
            online=True,
            zones=[ZoneMeasuredStatus(id="zone_a", temp=21.5)],
        ),
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    climate_state = hass.states.get("climate.bedroom")
    assert climate_state is not None
    assert climate_state.state == "auto"
    assert climate_state.attributes["friendly_name"] == "Bedroom"

    sensor_state = hass.states.get("sensor.bedroom_temperature")
    assert sensor_state is not None
    assert sensor_state.state == "21.5"
    assert sensor_state.attributes["friendly_name"] == "Bedroom Temperature"
    assert hass.states.get("climate.bedroom_right") is None
    assert hass.states.get("climate.bedroom_left") is None


async def test_heat_relief_is_ignored_consistently(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test non-cooling thermal relief reads as inactive across all entities."""
    mock_orionsleep_client.async_get_device_state.return_value = DeviceState(
        serial_number="SN0012345",
        zones=[
            ZoneState(
                id="zone_a",
                temp=45.0,
                on=True,
                thermal_relief=ThermalReliefState(type="heat", end_time=1764912000000),
            ),
            ZoneState(id="zone_b", temp=22.0, on=False),
        ],
        status=DeviceStatus(
            online=True,
            zones=[
                ZoneMeasuredStatus(id="zone_a", temp=30.0),
                ZoneMeasuredStatus(id="zone_b", temp=22.0),
            ],
        ),
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    climate_state = hass.states.get(ZONE_RIGHT_ENTITY_ID)
    assert climate_state is not None
    assert climate_state.attributes["preset_mode"] == PRESET_NONE
    binary_state = hass.states.get("binary_sensor.bedroom_right_thermal_relief")
    assert binary_state is not None
    assert binary_state.state == "off"
    end_time_state = hass.states.get("sensor.bedroom_right_thermal_relief_ends")
    assert end_time_state is not None
    assert end_time_state.state == "unknown"
