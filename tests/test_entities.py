"""Test Orion Sleep binary_sensor, number, sensor, and switch entities."""

from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from homeassistant.components.number import (
    ATTR_VALUE,
    SERVICE_SET_VALUE,
)
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from orionsleep import OrionSleepConnectionError
from pytest_homeassistant.common import MockConfigEntry

from .conftest import DEVICE_ID, build_device_state


@pytest.mark.usefixtures("mock_orionsleep_client")
async def test_binary_sensor_and_sensor_states(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test binary_sensor and sensor entity states from coordinator data."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    expected_states = {
        "binary_sensor.bedroom_connectivity": STATE_ON,
        "binary_sensor.bedroom_water_level": STATE_OFF,
        "binary_sensor.bedroom_right_thermal_relief": STATE_ON,
        "binary_sensor.bedroom_left_thermal_relief": STATE_OFF,
        "binary_sensor.orion_sleep_account_sleep_session": STATE_ON,
        "sensor.bedroom_water_status": "ok",
        "sensor.bedroom_right_thermal_relief_ends": "2025-12-05T05:20:00+00:00",
        "sensor.bedroom_left_thermal_relief_ends": STATE_UNKNOWN,
        "sensor.orion_sleep_account_sleep_score": "88.0",
        "sensor.orion_sleep_account_sleep_rating": "Good",
        "sensor.orion_sleep_account_away_return_date": "2027-01-10",
    }
    for entity_id, expected in expected_states.items():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.state == expected, entity_id


async def test_led_brightness_number(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test reading and updating LED brightness."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "number.bedroom_led_brightness"
    assert hass.states.get(entity_id).state == "40.0"  # type: ignore[union-attr]

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: 75},
        blocking=True,
    )
    mock_orionsleep_client.async_update_device_settings.assert_awaited_once_with(
        DEVICE_ID, led_brightness=75
    )

    mock_orionsleep_client.async_update_device_settings.side_effect = (
        OrionSleepConnectionError("Network error")
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: 10},
            blocking=True,
        )


async def test_quiet_mode_switch(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test toggling device quiet mode."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "switch.bedroom_quiet_mode"
    assert hass.states.get(entity_id).state == STATE_OFF  # type: ignore[union-attr]

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
    )
    mock_orionsleep_client.async_update_device_settings.assert_awaited_once_with(
        DEVICE_ID, quiet_mode=True
    )

    mock_orionsleep_client.async_update_device_settings.reset_mock()
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
    )
    mock_orionsleep_client.async_update_device_settings.assert_awaited_once_with(
        DEVICE_ID, quiet_mode=False
    )

    mock_orionsleep_client.async_update_device_settings.side_effect = (
        OrionSleepConnectionError("Network error")
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_ON,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )


async def test_water_fill_problem_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test non-unknown water_fill flags the water binary sensor and raw status."""
    mock_orionsleep_client.async_get_device_state.return_value = replace(
        build_device_state(), water_fill="needs_water"
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    water_problem = hass.states.get("binary_sensor.bedroom_water_level")
    water_status = hass.states.get("sensor.bedroom_water_status")
    assert water_problem is not None
    assert water_status is not None
    assert water_problem.state == STATE_ON
    assert water_status.state == "needs_water"


async def test_away_mode_switch(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test toggling account away mode."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "switch.orion_sleep_account_away_mode"
    assert hass.states.get(entity_id).state == STATE_OFF  # type: ignore[union-attr]

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
    )
    mock_orionsleep_client.async_set_away.assert_awaited_once_with(True)

    mock_orionsleep_client.async_set_away.reset_mock()
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
    )
    mock_orionsleep_client.async_set_away.assert_awaited_once_with(False)

    mock_orionsleep_client.async_set_away.side_effect = OrionSleepConnectionError(
        "Network error"
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_ON,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
