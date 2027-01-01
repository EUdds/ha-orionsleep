"""Config flow for the Orion Sleep integration."""

import logging
from collections.abc import Mapping
from typing import Any, override

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from orionsleep import (
    ApiKeyAuth,
    DevicesResponse,
    OrionSleepAuthError,
    OrionSleepClient,
    OrionSleepError,
)

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

API_KEYS_URL = "https://docs.orionsleep.com/api-keys"
DESCRIPTION_PLACEHOLDERS = {"api_keys_url": API_KEYS_URL}

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(probatio.Secret(CONF_API_KEY)): str,
    }
)


async def _async_validate_api_key(hass: HomeAssistant, api_key: str) -> DevicesResponse:
    """Validate the API key by listing devices for the account."""
    client = OrionSleepClient(ApiKeyAuth(async_get_clientsession(hass), api_key))
    return await client.async_list_devices()


class OrionSleepConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Orion Sleep."""

    VERSION = 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            try:
                account = await _async_validate_api_key(self.hass, api_key)
            except OrionSleepAuthError, ValueError:
                errors["base"] = "invalid_auth"
            except OrionSleepError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(account.user_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Orion Sleep",
                    data={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders=DESCRIPTION_PLACEHOLDERS,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication upon an API authentication error."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm reauthentication with a new API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            try:
                account = await _async_validate_api_key(self.hass, api_key)
            except OrionSleepAuthError, ValueError:
                errors["base"] = "invalid_auth"
            except OrionSleepError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(account.user_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    data_updates={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders=DESCRIPTION_PLACEHOLDERS,
        )
