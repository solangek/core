"""Common fixtures for the vitrea tests."""

from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry
from vitreaclient import DeviceStatus
from vitreaclient.api import EventEmitter

from homeassistant.components.vitrea.const import DOMAIN
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

from . import emit_status


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return the default mocked config entry."""
    return MockConfigEntry(
        title="Vitrea Integration",
        domain=DOMAIN,
        data={
            CONF_HOST: "192.168.1.100",
            CONF_PORT: 11502,
        },
        unique_id="vitrea_192.168.1.100_11502",
    )


@pytest.fixture
def mock_vitrea_client() -> Generator[MagicMock]:
    """Return a mocked VitreaClient."""
    client = MagicMock()
    client.connect = AsyncMock()
    client.disconnect = AsyncMock()
    client.start_read_task = AsyncMock()

    # The real emitter keeps the mock honest: on() does not return an unsubscribe
    client.emitter = EventEmitter()
    client.on = client.emitter.on
    client.off = client.emitter.off
    client.is_connected.return_value = True

    async def mock_status_request() -> None:
        """Report a cover at 50%, as the box does when asked for its status."""
        emit_status(client, "01", "01", DeviceStatus.BLIND, "050")

    # Use AsyncMock but set side_effect to call our custom mock function
    client.status_request = AsyncMock(side_effect=mock_status_request)
    client.blind_open = AsyncMock()
    client.blind_close = AsyncMock()
    client.blind_stop = AsyncMock()
    client.blind_percent = AsyncMock()
    client.key_on = AsyncMock()
    client.key_off = AsyncMock()
    client.set_timer = AsyncMock()

    return client


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_vitrea_client: MagicMock,
) -> MockConfigEntry:
    """Set up the vitrea integration for testing."""
    mock_config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.vitrea.VitreaClient", return_value=mock_vitrea_client
    ):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        # Wait again to ensure entity discovery callbacks are processed
        await hass.async_block_till_done()

    return mock_config_entry


@pytest.fixture
def mock_cover_event():
    """Return a mock cover status event."""
    event = MagicMock()
    event.node = "01"
    event.key = "01"
    event.status = DeviceStatus.BLIND
    event.data = "050"  # 50% position
    return event
