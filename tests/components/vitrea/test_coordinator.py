"""Test how the vitrea integration follows the connection to the box."""

from datetime import timedelta
from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from vitreaclient import DeviceStatus, VitreaResponse

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from . import emit_status

ENTITY_ID = "cover.node_01_blind_01"


async def _advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    """Let the coordinator reach its next scheduled refresh."""
    freezer.tick(delta + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _is_available(hass: HomeAssistant) -> bool:
    """Return if the cover is available."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    return state.state != STATE_UNAVAILABLE


@pytest.mark.usefixtures("init_integration")
async def test_entities_unavailable_while_disconnected(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Entities are unavailable during an outage and recover soon after it."""
    mock_vitrea_client.status_request.reset_mock()
    mock_vitrea_client.is_connected.return_value = False
    await _advance(hass, freezer, timedelta(minutes=5))
    assert not _is_available(hass)
    mock_vitrea_client.status_request.assert_not_called()

    mock_vitrea_client.is_connected.return_value = True
    await _advance(hass, freezer, timedelta(seconds=30))
    assert _is_available(hass)


@pytest.mark.usefixtures("init_integration")
@pytest.mark.parametrize("side_effect", [ConnectionError, TimeoutError, RuntimeError])
async def test_entities_unavailable_on_failed_request(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    freezer: FrozenDateTimeFactory,
    side_effect: type[Exception],
) -> None:
    """Entities are unavailable when the box cannot be asked for its status."""
    mock_vitrea_client.status_request.side_effect = side_effect
    await _advance(hass, freezer, timedelta(minutes=5))
    assert not _is_available(hass)


@pytest.mark.usefixtures("init_integration")
async def test_unhandled_status_is_ignored(
    hass: HomeAssistant, mock_vitrea_client: MagicMock
) -> None:
    """A status without a matching platform does not create an entity."""
    entities = hass.states.async_entity_ids()
    emit_status(mock_vitrea_client, "01", "09", DeviceStatus.SATELLITE_SHORT, None)
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids() == entities


async def test_unload_stops_listening(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_vitrea_client: MagicMock,
) -> None:
    """Unloading removes the status listener and disconnects."""
    assert await hass.config_entries.async_unload(init_integration.entry_id)

    assert init_integration.state is ConfigEntryState.NOT_LOADED
    assert not mock_vitrea_client.emitter._events[VitreaResponse.STATUS]
    mock_vitrea_client.disconnect.assert_awaited_once()
