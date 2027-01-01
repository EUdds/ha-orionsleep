"""Sensor platform for the Orion Sleep integration."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import (
    OrionSleepConfigEntry,
    OrionSleepCoordinator,
    OrionSleepData,
    OrionSleepZoneData,
)
from .entity import (
    OrionSleepAccountEntity,
    OrionSleepEntity,
    OrionSleepZoneEntity,
)

type SensorValue = float | int | str | date | datetime | None


def _thermal_relief_end_time(zone: OrionSleepZoneData) -> datetime | None:
    """Convert cooling thermal relief epoch ms to an aware UTC datetime."""
    if (
        not zone.cooling_relief_active
        or zone.thermal_relief is None
        or zone.thermal_relief.end_time is None
    ):
        return None
    return datetime.fromtimestamp(zone.thermal_relief.end_time / 1000, tz=UTC)


def _away_return_date(data: OrionSleepData) -> date | None:
    """Parse away return date string into a date object, if present."""
    sleep_config = data.sleep_configuration
    if (
        sleep_config is None
        or sleep_config.away is None
        or not sleep_config.away.returns_at
    ):
        return None
    try:
        return date.fromisoformat(sleep_config.away.returns_at[:10])
    except ValueError:
        return None


@dataclass(frozen=True, kw_only=True)
class OrionSleepZoneSensorEntityDescription(SensorEntityDescription):
    """Describe an Orion Sleep zone sensor."""

    zone_name_suffix: str
    value_fn: Callable[[OrionSleepZoneData], SensorValue]


@dataclass(frozen=True, kw_only=True)
class OrionSleepAccountSensorEntityDescription(SensorEntityDescription):
    """Describe an account-level Orion Sleep sensor."""

    value_fn: Callable[[OrionSleepData], SensorValue]


ZONE_SENSORS: tuple[OrionSleepZoneSensorEntityDescription, ...] = (
    OrionSleepZoneSensorEntityDescription(
        key="temperature",
        zone_name_suffix="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda zone: zone.current_temp,
    ),
    OrionSleepZoneSensorEntityDescription(
        key="thermal_relief_end_time",
        translation_key="thermal_relief_end_time",
        zone_name_suffix="thermal relief ends",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_thermal_relief_end_time,
    ),
)

ACCOUNT_SENSORS: tuple[OrionSleepAccountSensorEntityDescription, ...] = (
    OrionSleepAccountSensorEntityDescription(
        key="sleep_score",
        translation_key="sleep_score",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: (
            data.latest_insights.overview.score
            if data.latest_insights is not None
            and data.latest_insights.overview is not None
            else None
        ),
    ),
    OrionSleepAccountSensorEntityDescription(
        key="sleep_rating",
        translation_key="sleep_rating",
        value_fn=lambda data: (
            data.latest_insights.overview.rating
            if data.latest_insights is not None
            and data.latest_insights.overview is not None
            else None
        ),
    ),
    OrionSleepAccountSensorEntityDescription(
        key="away_return_date",
        translation_key="away_return_date",
        device_class=SensorDeviceClass.DATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_away_return_date,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OrionSleepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Orion Sleep sensors."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        OrionSleepAccountSensor(coordinator, description)
        for description in ACCOUNT_SENSORS
    ]
    for device_id, data in coordinator.data.devices.items():
        entities.append(OrionSleepWaterStatusSensor(coordinator, device_id))
        entities.extend(
            OrionSleepZoneSensor(coordinator, device_id, zone_id, description)
            for zone_id in data.zones
            for description in ZONE_SENSORS
        )
    async_add_entities(entities)


class OrionSleepZoneSensor(OrionSleepZoneEntity, SensorEntity):
    """A sensor for a zone of an Orion Sleep device."""

    entity_description: OrionSleepZoneSensorEntityDescription

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
        zone_id: str,
        description: OrionSleepZoneSensorEntityDescription,
    ) -> None:
        """Initialize the zone sensor."""
        super().__init__(coordinator, device_id, zone_id)
        self.entity_description = description
        label = self._zone_label
        if label is not None:
            self._attr_name = f"{label} {description.zone_name_suffix}"
        self._attr_unique_id = (
            f"{self.device_data.device.serial_number}_{zone_id}_{description.key}"
        )

    @property
    @override
    def native_value(self) -> SensorValue:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self._zone)


class OrionSleepWaterStatusSensor(OrionSleepEntity, SensorEntity):
    """Diagnostic sensor reporting the bed's water fill status."""

    _attr_translation_key = "water_fill"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        device_id: str,
    ) -> None:
        """Initialize the water status sensor."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{self.device_data.device.serial_number}_water_fill"

    @property
    @override
    def native_value(self) -> str | None:
        """Return 'ok' when Orion reports 'unknown' (no problem), else raw status."""
        status = self.device_data.state.water_fill
        if status is None:
            return None
        return "ok" if status == "unknown" else status


class OrionSleepAccountSensor(OrionSleepAccountEntity, SensorEntity):
    """Account-level sensor for Orion Sleep."""

    entity_description: OrionSleepAccountSensorEntityDescription

    def __init__(
        self,
        coordinator: OrionSleepCoordinator,
        description: OrionSleepAccountSensorEntityDescription,
    ) -> None:
        """Initialize the account sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.data.user_id}_{description.key}"

    @property
    @override
    def native_value(self) -> SensorValue:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data)
