"""Binary sensor platform for the Orion Sleep integration."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import (
    OrionSleepConfigEntry,
    OrionSleepCoordinator,
    OrionSleepDeviceData,
)
from .entity import (
    OrionSleepAccountEntity,
    OrionSleepEntity,
    OrionSleepZoneEntity,
)


@dataclass(frozen=True, kw_only=True)
class OrionSleepDeviceBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe a device-level Orion Sleep binary sensor."""

    is_on_fn: Callable[[OrionSleepDeviceData], bool | None]


DEVICE_BINARY_SENSORS: tuple[OrionSleepDeviceBinarySensorEntityDescription, ...] = (
    OrionSleepDeviceBinarySensorEntityDescription(
        key="connectivity",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda data: (
            data.state.status.online if data.state.status is not None else None
        ),
    ),
    OrionSleepDeviceBinarySensorEntityDescription(
        key="water_problem",
        translation_key="water_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda data: (
            None
            if data.state.water_fill is None
            else data.state.water_fill != "unknown"
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OrionSleepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Orion Sleep binary sensors."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [
        OrionSleepSleepSessionBinarySensor(coordinator)
    ]
    for device_id, data in coordinator.data.devices.items():
        entities.extend(
            OrionSleepDeviceBinarySensor(coordinator, device_id, description)
            for description in DEVICE_BINARY_SENSORS
        )
        entities.extend(
            OrionSleepThermalReliefBinarySensor(coordinator, device_id, zone_id)
            for zone_id in data.zones
        )
    async_add_entities(entities)


class OrionSleepDeviceBinarySensor(OrionSleepEntity, BinarySensorEntity):
    """Device-level binary sensor for an Orion Sleep bed."""

    entity_description: OrionSleepDeviceBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
        description: OrionSleepDeviceBinarySensorEntityDescription,
    ) -> None:
        """Initialize the device binary sensor."""
        super().__init__(coordinator, device_id)
        self.entity_description = description
        self._attr_unique_id = (
            f"{self.device_data.device.serial_number}_{description.key}"
        )

    @property
    @override
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        return self.entity_description.is_on_fn(self.device_data)


class OrionSleepThermalReliefBinarySensor(OrionSleepZoneEntity, BinarySensorEntity):
    """Binary sensor indicating whether cooling thermal relief is running."""

    _attr_translation_key = "thermal_relief"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
        zone_id: str,
    ) -> None:
        """Initialize the thermal relief binary sensor."""
        super().__init__(coordinator, device_id, zone_id)
        label = self._zone_label
        if label is not None:
            self._attr_name = f"{label} thermal relief"
        self._attr_unique_id = (
            f"{self.device_data.device.serial_number}_{zone_id}_thermal_relief"
        )

    @property
    @override
    def is_on(self) -> bool:
        """Return true when cooling thermal relief is active."""
        return self._zone.cooling_relief_active


class OrionSleepSleepSessionBinarySensor(OrionSleepAccountEntity, BinarySensorEntity):
    """Binary sensor indicating whether a sleep session is in progress."""

    _attr_translation_key = "sleep_in_progress"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator: OrionSleepCoordinator) -> None:
        """Initialize the sleep session binary sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.data.user_id}_sleep_in_progress"

    @property
    @override
    def is_on(self) -> bool:
        """Return true if any latest-day sleep session is in progress."""
        insights = self.coordinator.data.latest_insights
        if insights is None:
            return False
        return any(session.is_in_progress for session in insights.sessions)
