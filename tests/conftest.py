"""Common fixtures for the Orion Sleep tests."""

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import CONF_API_KEY
from orionsleep import (
    AwayConfiguration,
    Device,
    DevicePermissions,
    DevicesResponse,
    DeviceState,
    DeviceStatus,
    DeviceZone,
    InsightsGranularityData,
    InsightsPeriod,
    InsightsRange,
    InsightsResponse,
    PeriodOverview,
    SleepConfiguration,
    SleepSessionSummary,
    TemperatureRange,
    ThermalReliefState,
    UserRef,
    ZoneMeasuredStatus,
    ZoneState,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.orionsleep.const import DOMAIN

USER_ID = "9b2e4f10-5a7c-4d3b-8e61-0c9d2a4b7f33"
DEVICE_ID = "3f6c2a9e-8b1d-4c57-9a0e-2d4b7f1c6e85"
TEST_API_KEY = "os_test_api_key"


def build_devices_response(user_id: str = USER_ID) -> DevicesResponse:
    """Build a sample DevicesResponse."""
    return DevicesResponse(
        devices=[
            Device(
                id=DEVICE_ID,
                serial_number="SN0012345",
                name="Bedroom",
                zones=[
                    DeviceZone(id="zone_a", user=UserRef(id=user_id)),
                    DeviceZone(id="zone_b", user=None),
                ],
                temperature_range=TemperatureRange(min=10.0, max=45.0),
                permissions=DevicePermissions(role="owner", can={}),
            )
        ],
        shared_with=[],
        user_id=user_id,
    )


def build_device_state() -> DeviceState:
    """Build a sample DeviceState."""
    return DeviceState(
        serial_number="SN0012345",
        zones=[
            ZoneState(
                id="zone_a",
                temp=20.0,
                on=True,
                thermal_relief=ThermalReliefState(type="cool", end_time=1764912000000),
            ),
            ZoneState(id="zone_b", temp=22.0, on=False),
        ],
        led_brightness=40.0,
        quiet_mode=False,
        water_fill="unknown",
        status=DeviceStatus(
            online=True,
            zones=[
                ZoneMeasuredStatus(id="zone_a", temp=21.5),
                ZoneMeasuredStatus(id="zone_b", temp=22.0),
            ],
        ),
    )


def build_sleep_configuration() -> SleepConfiguration:
    """Build a sample SleepConfiguration."""
    return SleepConfiguration(
        away=AwayConfiguration(
            is_away=False,
            returns_at="2027-01-10",
            return_device_id=DEVICE_ID,
        ),
        zone_split_mode="split",
    )


def build_insights_response(user_id: str = USER_ID) -> InsightsResponse:
    """Build a sample InsightsResponse."""
    return InsightsResponse(
        user_id=user_id,
        timezone="America/Los_Angeles",
        granularities={
            "day": InsightsGranularityData(
                range=InsightsRange(
                    start_date="2027-01-01", end_date="2027-01-01", count=1
                ),
                data={
                    "2027-01-01": InsightsPeriod(
                        period_key="2027-01-01",
                        granularity="day",
                        overview=PeriodOverview(score=88.0, rating="Good"),
                        sessions=[
                            SleepSessionSummary(
                                session_id="session-1",
                                zone_id="zone_a",
                                is_in_progress=True,
                            )
                        ],
                    )
                },
            )
        },
    )


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Override async_setup_entry."""
    with patch(
        "custom_components.orionsleep.async_setup_entry", return_value=None
    ) as mock_setup_entry:
        yield mock_setup_entry


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a mock config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Orion Sleep",
        data={CONF_API_KEY: TEST_API_KEY},
        unique_id=USER_ID,
    )


@pytest.fixture
def mock_orionsleep_client() -> Generator[AsyncMock]:
    """Mock OrionSleepClient in both config_flow and integration setup."""
    with (
        patch(
            "custom_components.orionsleep.OrionSleepClient", autospec=True
        ) as mock_init_client,
        patch(
            "custom_components.orionsleep.config_flow.OrionSleepClient",
            new=mock_init_client,
        ),
    ):
        client = mock_init_client.return_value
        client.async_list_devices.return_value = build_devices_response()
        client.async_get_device_state.return_value = build_device_state()
        client.async_get_sleep_configuration.return_value = build_sleep_configuration()
        client.async_get_insights.return_value = build_insights_response()
        yield client
