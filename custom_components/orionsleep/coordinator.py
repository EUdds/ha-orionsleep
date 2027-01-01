"""Coordinator for Orion Sleep."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta
from time import monotonic
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from orionsleep import (
    Device,
    DeviceState,
    InsightsGranularity,
    InsightsPeriod,
    InsightsResponse,
    OrionSleepApiError,
    OrionSleepAuthError,
    OrionSleepClient,
    OrionSleepError,
    OrionSleepRateLimitError,
    SleepConfiguration,
    ThermalReliefState,
    ThermalReliefType,
)

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

INSIGHTS_UPDATE_INTERVAL = timedelta(minutes=15)

type OrionSleepConfigEntry = ConfigEntry[OrionSleepCoordinator]


@dataclass(frozen=True, slots=True)
class OrionSleepZoneData:
    """Combined metadata, control state, and measured state for a zone."""

    id: str
    user_id: str | None = None
    on: bool | None = None
    target_temp: float | None = None
    current_temp: float | None = None
    thermal_relief: ThermalReliefState | None = None

    @property
    def cooling_relief_active(self) -> bool:
        """Return whether cooling thermal relief is active on this zone."""
        return (
            self.thermal_relief is not None
            and self.thermal_relief.type == ThermalReliefType.COOL
        )


@dataclass(frozen=True, slots=True)
class OrionSleepDeviceData:
    """Metadata and latest state for an Orion Sleep device."""

    device: Device
    state: DeviceState
    zones: dict[str, OrionSleepZoneData]


@dataclass(frozen=True, slots=True)
class OrionSleepData:
    """All polled data for an Orion Sleep account."""

    user_id: str
    devices: dict[str, OrionSleepDeviceData]
    sleep_configuration: SleepConfiguration | None
    latest_insights: InsightsPeriod | None


def _build_zones(device: Device, state: DeviceState) -> dict[str, OrionSleepZoneData]:
    """Merge per-zone metadata, control state, and measured readings by zone ID."""
    meta_by_id = {zone.id: zone for zone in device.zones}
    state_by_id = {zone.id: zone for zone in state.zones}
    measured_by_id = (
        {zone.id: zone for zone in state.status.zones}
        if state.status is not None
        else {}
    )
    zone_ids = dict.fromkeys((*meta_by_id, *state_by_id, *measured_by_id))

    zones: dict[str, OrionSleepZoneData] = {}
    for zone_id in zone_ids:
        meta = meta_by_id.get(zone_id)
        zone_state = state_by_id.get(zone_id)
        measured = measured_by_id.get(zone_id)
        zones[zone_id] = OrionSleepZoneData(
            id=zone_id,
            user_id=meta.user.id if meta and meta.user else None,
            on=zone_state.on if zone_state else None,
            target_temp=zone_state.temp if zone_state else None,
            current_temp=measured.temp if measured else None,
            thermal_relief=zone_state.thermal_relief if zone_state else None,
        )
    return zones


def _latest_day_insights(insights: InsightsResponse) -> InsightsPeriod | None:
    """Return the most recent daily insights period, if available."""
    day_data = insights.granularities.get(InsightsGranularity.DAY)
    if day_data is None or not day_data.data:
        return None
    return day_data.data[max(day_data.data)]


class OrionSleepCoordinator(DataUpdateCoordinator[OrionSleepData]):
    """Fetch the status of an Orion Sleep account."""

    config_entry: OrionSleepConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: OrionSleepConfigEntry,
        client: OrionSleepClient,
    ) -> None:
        """Init the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=1),
        )
        self.client = client
        self._last_insights_refresh: float | None = None

    async def _async_fetch_sleep_configuration(self) -> SleepConfiguration | None:
        """Fetch sleep configuration, preserving cached data on non-fatal errors."""
        try:
            return await self.client.async_get_sleep_configuration()
        except OrionSleepAuthError, OrionSleepRateLimitError:
            raise
        except OrionSleepError as err:
            _LOGGER.debug("Skipping sleep configuration update: %s", err)
            return self.data.sleep_configuration if self.data is not None else None

    async def _async_fetch_insights(self) -> InsightsPeriod | None:
        """Fetch daily insights at most once per INSIGHTS_UPDATE_INTERVAL."""
        now = monotonic()
        if (
            self._last_insights_refresh is not None
            and now - self._last_insights_refresh
            < INSIGHTS_UPDATE_INTERVAL.total_seconds()
        ):
            return self.data.latest_insights if self.data is not None else None

        try:
            insights = await self.client.async_get_insights(
                granularity=InsightsGranularity.DAY,
                count=1,
                include_all_sessions=True,
            )
        except OrionSleepAuthError, OrionSleepRateLimitError:
            raise
        except OrionSleepError as err:
            _LOGGER.debug("Skipping insights update: %s", err)
            return self.data.latest_insights if self.data is not None else None
        else:
            self._last_insights_refresh = now
            return _latest_day_insights(insights)

    async def _async_fetch_device_state(self, device_id: str) -> DeviceState | None:
        """Fetch live state for a device, returning None if it has no state yet."""
        try:
            return await self.client.async_get_device_state(device_id)
        except OrionSleepApiError as err:
            if err.status == 404:
                _LOGGER.debug("Device %s has no live state yet: %s", device_id, err)
                return None
            raise

    @override
    async def _async_update_data(self) -> OrionSleepData:
        """Fetch the latest status from the Orion Sleep API."""
        try:
            account, sleep_config, latest_insights = await asyncio.gather(
                self.client.async_list_devices(),
                self._async_fetch_sleep_configuration(),
                self._async_fetch_insights(),
            )
            states = await asyncio.gather(
                *(
                    self._async_fetch_device_state(device.id)
                    for device in account.devices
                )
            )
        except OrionSleepAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication with Orion Sleep failed"
            ) from err
        except OrionSleepRateLimitError as err:
            raise UpdateFailed(
                "Orion Sleep API rate limit exceeded",
                retry_after=err.retry_after,
            ) from err
        except OrionSleepError as err:
            raise UpdateFailed(
                f"Error communicating with Orion Sleep API: {err}"
            ) from err
        else:
            return OrionSleepData(
                user_id=account.user_id,
                devices={
                    device.id: OrionSleepDeviceData(
                        device=device,
                        state=state,
                        zones=_build_zones(device, state),
                    )
                    for device, state in zip(account.devices, states, strict=True)
                    if state is not None
                },
                sleep_configuration=sleep_config,
                latest_insights=latest_insights,
            )
