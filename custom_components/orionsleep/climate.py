"""Climate platform for the Orion Sleep integration."""

from typing import Any, override

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    PRESET_NONE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from orionsleep import OrionSleepError, ThermalReliefType

from .coordinator import OrionSleepConfigEntry, OrionSleepCoordinator
from .entity import OrionSleepZoneEntity

PRESET_THERMAL_RELIEF = "thermal_relief"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OrionSleepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Orion Sleep climate entities."""
    coordinator = entry.runtime_data

    async_add_entities(
        OrionSleepZone(coordinator, device_id, zone_id)
        for device_id, data in coordinator.data.devices.items()
        for zone_id in data.zones
    )


class OrionSleepZone(OrionSleepZoneEntity, ClimateEntity):
    """An individually controlled Orion Sleep smart-cover zone."""

    _attr_translation_key = "zone"
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.AUTO]
    _attr_preset_modes = [
        PRESET_NONE,
        PRESET_THERMAL_RELIEF,
    ]
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.PRESET_MODE
    )

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
        zone_id: str,
    ) -> None:
        """Initialize the sleep zone."""
        super().__init__(coordinator, device_id, zone_id)
        self._attr_name = self._zone_label
        self._attr_unique_id = f"{self.device_data.device.serial_number}_{zone_id}"
        self._attr_min_temp = self.device_data.device.temperature_range.min
        self._attr_max_temp = self.device_data.device.temperature_range.max

    @property
    @override
    def hvac_mode(self) -> HVACMode | None:
        """Return current HVAC mode."""
        if self._zone.on is None:
            return None
        return HVACMode.AUTO if self._zone.on else HVACMode.OFF

    @property
    @override
    def native_current_temperature(self) -> float | None:
        """Return the current temperature of the zone."""
        return self._zone.current_temp

    @property
    @override
    def native_target_temperature(self) -> float | None:
        """Return the target temperature of the zone."""
        return self._zone.target_temp

    @property
    @override
    def preset_mode(self) -> str:
        """Return the active thermal relief preset."""
        return (
            PRESET_THERMAL_RELIEF if self._zone.cooling_relief_active else PRESET_NONE
        )

    async def _async_set_zone(
        self, *, temp: float | None = None, on: bool | None = None
    ) -> None:
        """Send a zone update to the Orion Sleep API and request a refresh."""
        try:
            await self.coordinator.client.async_set_zone(
                self._device_id, self._zone_id, temp=temp, on=on
            )
        except OrionSleepError as err:
            raise HomeAssistantError(
                f"Failed to update Orion Sleep zone {self._zone_id}"
            ) from err
        await self.coordinator.async_request_refresh()

    @override
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target HVAC mode."""
        await self._async_set_zone(on=hvac_mode == HVACMode.AUTO)

    @override
    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature."""
        temp: float | None = kwargs.get(ATTR_TEMPERATURE)
        hvac_mode: HVACMode | None = kwargs.get(ATTR_HVAC_MODE)
        on = hvac_mode == HVACMode.AUTO if hvac_mode is not None else None
        if temp is None and on is None:
            return
        await self._async_set_zone(temp=temp, on=on)

    @override
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Start or cancel thermal relief for this zone."""
        try:
            if preset_mode == PRESET_NONE:
                await self.coordinator.client.async_cancel_thermal_relief(
                    self._device_id, zones=[self._zone_id]
                )
            elif preset_mode == PRESET_THERMAL_RELIEF:
                await self.coordinator.client.async_start_thermal_relief(
                    self._device_id, ThermalReliefType.COOL, [self._zone_id]
                )
        except OrionSleepError as err:
            raise HomeAssistantError(
                f"Failed to set thermal relief for Orion Sleep zone {self._zone_id}"
            ) from err
        await self.coordinator.async_request_refresh()
