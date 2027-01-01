"""Base entities for the Orion Sleep integration."""

from typing import override

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from orionsleep import ZoneId

from .const import DOMAIN
from .coordinator import (
    OrionSleepCoordinator,
    OrionSleepDeviceData,
    OrionSleepZoneData,
)

ZONE_SIDE_NAMES: dict[str, str] = {
    ZoneId.ZONE_A: "Right",
    ZoneId.ZONE_B: "Left",
}


class OrionSleepAccountEntity(CoordinatorEntity[OrionSleepCoordinator]):
    """Base entity for account-level Orion Sleep data and controls."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: OrionSleepCoordinator) -> None:
        """Initialize the account entity."""
        super().__init__(coordinator)
        user_id = coordinator.data.user_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"account_{user_id}")},
            manufacturer="Orion Sleep",
            name="Orion Sleep Account",
            entry_type=DeviceEntryType.SERVICE,
        )


class OrionSleepEntity(CoordinatorEntity[OrionSleepCoordinator]):
    """Base entity for an Orion Sleep device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._device_id = device_id
        device = coordinator.data.devices[device_id].device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="Orion Sleep",
            name=device.name or "Orion Sleep",
            serial_number=device.serial_number,
        )

    @property
    def device_data(self) -> OrionSleepDeviceData:
        """Return the latest data for this device."""
        return self.coordinator.data.devices[self._device_id]

    @property
    @override
    def available(self) -> bool:
        """Return if entity is available."""
        return super().available and self._device_id in self.coordinator.data.devices


class OrionSleepZoneEntity(OrionSleepEntity):
    """Base entity for a single zone of an Orion Sleep device."""

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
        zone_id: str,
    ) -> None:
        """Initialize the zone entity."""
        super().__init__(coordinator, device_id)
        self._zone_id = zone_id

    @property
    def _zone(self) -> OrionSleepZoneData:
        """Return combined data for this zone."""
        return self.device_data.zones[self._zone_id]

    @property
    def _zone_label(self) -> str | None:
        """Return the side label for multi-zone beds, or None for single-zone beds."""
        if len(self.device_data.zones) <= 1:
            return None
        return ZONE_SIDE_NAMES.get(
            self._zone_id, self._zone_id.replace("_", " ").title()
        )

    @property
    @override
    def available(self) -> bool:
        """Return if entity is available."""
        return super().available and self._zone_id in self.device_data.zones
