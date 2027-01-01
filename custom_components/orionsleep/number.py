"""Number platform for the Orion Sleep integration."""

from typing import override

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from orionsleep import OrionSleepError

from .coordinator import OrionSleepConfigEntry, OrionSleepCoordinator
from .entity import OrionSleepEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OrionSleepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Orion Sleep number entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        OrionSleepLedBrightnessNumber(coordinator, device_id)
        for device_id in coordinator.data.devices
    )


class OrionSleepLedBrightnessNumber(OrionSleepEntity, NumberEntity):
    """LED brightness control for an Orion Sleep device."""

    _attr_translation_key = "led_brightness"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
    ) -> None:
        """Initialize the LED brightness number entity."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{self.device_data.device.serial_number}_led_brightness"

    @property
    @override
    def native_value(self) -> float | None:
        """Return the current LED brightness percentage."""
        return self.device_data.state.led_brightness

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Update the LED brightness."""
        try:
            await self.coordinator.client.async_update_device_settings(
                self._device_id, led_brightness=round(value)
            )
        except OrionSleepError as err:
            raise HomeAssistantError(
                "Failed to update Orion Sleep LED brightness"
            ) from err
        await self.coordinator.async_request_refresh()
