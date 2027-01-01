"""Switch platform for the Orion Sleep integration."""

from typing import Any, override

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from orionsleep import OrionSleepError

from .coordinator import OrionSleepConfigEntry, OrionSleepCoordinator
from .entity import OrionSleepAccountEntity, OrionSleepEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OrionSleepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Orion Sleep switches."""
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = [OrionSleepAwayModeSwitch(coordinator)]
    entities.extend(
        OrionSleepQuietModeSwitch(coordinator, device_id)
        for device_id in coordinator.data.devices
    )
    async_add_entities(entities)


class OrionSleepQuietModeSwitch(OrionSleepEntity, SwitchEntity):
    """Quiet mode switch for an Orion Sleep device."""

    _attr_translation_key = "quiet_mode"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
    ) -> None:
        """Initialize the quiet mode switch."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{self.device_data.device.serial_number}_quiet_mode"

    @property
    @override
    def is_on(self) -> bool | None:
        """Return whether quiet mode is enabled."""
        return self.device_data.state.quiet_mode

    async def _async_set_quiet_mode(self, enabled: bool) -> None:
        """Send quiet mode setting and refresh coordinator data."""
        try:
            await self.coordinator.client.async_update_device_settings(
                self._device_id, quiet_mode=enabled
            )
        except OrionSleepError as err:
            raise HomeAssistantError("Failed to update Orion Sleep quiet mode") from err
        await self.coordinator.async_request_refresh()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable quiet mode."""
        await self._async_set_quiet_mode(True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable quiet mode."""
        await self._async_set_quiet_mode(False)


class OrionSleepAwayModeSwitch(OrionSleepAccountEntity, SwitchEntity):
    """Away mode switch for the Orion Sleep account."""

    _attr_translation_key = "away_mode"

    def __init__(self, coordinator: OrionSleepCoordinator) -> None:
        """Initialize the away mode switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.data.user_id}_away_mode"

    @property
    @override
    def is_on(self) -> bool | None:
        """Return whether away mode is active."""
        sleep_config = self.coordinator.data.sleep_configuration
        if sleep_config is None or sleep_config.away is None:
            return None
        return sleep_config.away.is_away

    async def _async_set_away(self, is_away: bool) -> None:
        """Send away status and refresh coordinator data."""
        try:
            await self.coordinator.client.async_set_away(is_away)
        except OrionSleepError as err:
            raise HomeAssistantError("Failed to update Orion Sleep away mode") from err
        await self.coordinator.async_request_refresh()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable away mode."""
        await self._async_set_away(True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable away mode."""
        await self._async_set_away(False)
