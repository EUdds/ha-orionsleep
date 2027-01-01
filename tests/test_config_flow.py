"""Test the Orion Sleep config flow."""

from unittest.mock import AsyncMock

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from orionsleep import (
    OrionSleepAuthError,
    OrionSleepConnectionError,
    OrionSleepRateLimitError,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.orionsleep.const import DOMAIN

from .conftest import TEST_API_KEY, USER_ID, build_devices_response


@pytest.mark.usefixtures("mock_orionsleep_client")
async def test_user_flow(hass: HomeAssistant, mock_setup_entry: AsyncMock) -> None:
    """Test successful user setup flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: f"  {TEST_API_KEY}  "},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Orion Sleep"
    assert result["data"] == {CONF_API_KEY: TEST_API_KEY}
    assert result["result"].unique_id == USER_ID
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.parametrize(
    ("side_effect", "expected_error"),
    [
        pytest.param(
            OrionSleepAuthError("Unauthorized", status=401, code="unauthorized"),
            "invalid_auth",
            id="invalid_auth",
        ),
        pytest.param(
            OrionSleepConnectionError("Connection failed"),
            "cannot_connect",
            id="cannot_connect",
        ),
        pytest.param(
            OrionSleepRateLimitError("Rate limited", status=429, retry_after=30.0),
            "cannot_connect",
            id="rate_limited",
        ),
        pytest.param(
            RuntimeError("Boom"),
            "unknown",
            id="unknown",
        ),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    mock_orionsleep_client: AsyncMock,
    mock_setup_entry: AsyncMock,
    side_effect: Exception,
    expected_error: str,
) -> None:
    """Test error handling and recovery in the user flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    mock_orionsleep_client.async_list_devices.side_effect = side_effect
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: TEST_API_KEY},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}

    mock_orionsleep_client.async_list_devices.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: TEST_API_KEY},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_API_KEY: TEST_API_KEY}
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.usefixtures("mock_orionsleep_client")
async def test_user_flow_blank_api_key(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    """Test whitespace-only API key returns invalid_auth and recovers."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "   "},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: TEST_API_KEY},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.usefixtures("mock_orionsleep_client")
async def test_user_flow_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test aborting when the Orion Sleep account is already configured."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: TEST_API_KEY},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.usefixtures("mock_orionsleep_client", "mock_setup_entry")
async def test_reauth_flow(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test successful reauthentication updates the API key."""
    mock_config_entry.add_to_hass(hass)

    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "os_new_api_key"},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_KEY] == "os_new_api_key"


@pytest.mark.parametrize(
    ("side_effect", "expected_error"),
    [
        pytest.param(
            OrionSleepAuthError("Unauthorized", status=401, code="unauthorized"),
            "invalid_auth",
            id="invalid_auth",
        ),
        pytest.param(
            OrionSleepConnectionError("Connection failed"),
            "cannot_connect",
            id="cannot_connect",
        ),
        pytest.param(
            RuntimeError("Boom"),
            "unknown",
            id="unknown",
        ),
    ],
)
@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_flow_errors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
    side_effect: Exception,
    expected_error: str,
) -> None:
    """Test error handling and recovery in the reauth flow."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)

    mock_orionsleep_client.async_list_devices.side_effect = side_effect
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "os_bad_key"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}

    mock_orionsleep_client.async_list_devices.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "os_new_api_key"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_KEY] == "os_new_api_key"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_flow_unique_id_mismatch(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_orionsleep_client: AsyncMock,
) -> None:
    """Test reauthentication aborts if the new key belongs to another account."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)

    mock_orionsleep_client.async_list_devices.return_value = build_devices_response(
        user_id="different-user-id"
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "os_other_account_key"},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert mock_config_entry.data[CONF_API_KEY] == TEST_API_KEY
