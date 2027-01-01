"""The Orion Sleep integration."""

from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from orionsleep import ApiKeyAuth, OrionSleepClient

from .coordinator import OrionSleepConfigEntry, OrionSleepCoordinator

_PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: OrionSleepConfigEntry) -> None:
    """Set up Orion Sleep from a config entry."""
    client = OrionSleepClient(
        ApiKeyAuth(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    )
    coordinator = OrionSleepCoordinator(hass, entry, client)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: OrionSleepConfigEntry) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, _PLATFORMS)
