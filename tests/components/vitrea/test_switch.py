"""Test the vitrea switch platform."""

from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry
from vitreaclient import DeviceStatus

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import emit_status

ENTITY_ID = "switch.node_01_switch_02"


@pytest.fixture(autouse=True)
async def discovered_switch(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_vitrea_client: MagicMock,
) -> None:
    """Report a switch after setup, as the box does."""
    emit_status(mock_vitrea_client, "01", "02", DeviceStatus.SWITCH_ON, None)
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("status", "state"),
    [
        pytest.param(DeviceStatus.SWITCH_ON, STATE_ON, id="switch_on"),
        pytest.param(DeviceStatus.SWITCH_OFF, STATE_OFF, id="switch_off"),
        pytest.param(DeviceStatus.BOILER_ON, STATE_ON, id="boiler_on"),
        pytest.param(DeviceStatus.BOILER_OFF, STATE_OFF, id="boiler_off"),
    ],
)
async def test_switch_state_updates_from_events(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_vitrea_client: MagicMock,
    status: DeviceStatus,
    state: str,
) -> None:
    """The switch follows the state pushed by the box."""
    emit_status(mock_vitrea_client, "01", "02", status, None)
    await hass.async_block_till_done()

    switch = hass.states.get(ENTITY_ID)
    assert switch is not None
    assert switch.state == state
    entry = entity_registry.async_get(ENTITY_ID)
    assert entry is not None
    assert entry.unique_id == "01_02"


@pytest.mark.parametrize(
    ("service", "client_method"), [("turn_on", "key_on"), ("turn_off", "key_off")]
)
async def test_switch_actions(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    service: str,
    client_method: str,
) -> None:
    """Switch actions send the matching command."""
    await hass.services.async_call(
        "switch", service, {"entity_id": ENTITY_ID}, blocking=True
    )
    getattr(mock_vitrea_client, client_method).assert_awaited_once_with("01", "02")


async def test_switch_action_raises_on_client_error(
    hass: HomeAssistant, mock_vitrea_client: MagicMock
) -> None:
    """A failing command is reported to the user."""
    mock_vitrea_client.key_on.side_effect = OSError
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": ENTITY_ID}, blocking=True
        )


async def test_switch_action_raises_when_disconnected(
    hass: HomeAssistant, mock_vitrea_client: MagicMock
) -> None:
    """A command is refused, not silently lost, while the box is disconnected."""
    mock_vitrea_client.is_connected.return_value = False
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": ENTITY_ID}, blocking=True
        )
    mock_vitrea_client.key_on.assert_not_called()
