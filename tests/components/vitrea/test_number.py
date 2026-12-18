"""Test the vitrea number (boiler timer) platform."""

from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry
from vitreaclient.constants import DeviceStatus

from homeassistant.components.vitrea.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er


def _emit_boiler(
    client: MagicMock, node: str, key: str, status: DeviceStatus, data: str | None
) -> None:
    """Push a boiler status event through the mocked client's callback."""
    event = MagicMock()
    event.node = node
    event.key = key
    event.status = status
    event.data = data
    client._status_callback(event)


@pytest.fixture
async def boiler_timer_entity_id(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_vitrea_client: MagicMock,
    entity_registry: er.EntityRegistry,
) -> str:
    """Discover a boiler and return its timer number entity_id."""
    _emit_boiler(mock_vitrea_client, "02", "01", DeviceStatus.BOILER_ON, "45")
    await hass.async_block_till_done()

    entity_id = entity_registry.async_get_entity_id("number", DOMAIN, "02_01_timer")
    assert entity_id is not None
    return entity_id


@pytest.mark.usefixtures("init_integration")
async def test_boiler_creates_switch_and_timer(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    entity_registry: er.EntityRegistry,
) -> None:
    """A boiler event creates a switch and a distinct timer, without colliding."""
    _emit_boiler(mock_vitrea_client, "02", "01", DeviceStatus.BOILER_ON, "45")
    await hass.async_block_till_done()

    assert entity_registry.async_get_entity_id("switch", DOMAIN, "02_01") is not None
    assert (
        entity_registry.async_get_entity_id("number", DOMAIN, "02_01_timer") is not None
    )


async def test_timer_value_updates_from_events(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    boiler_timer_entity_id: str,
) -> None:
    """The timer reflects the device value and updates on later events."""
    state = hass.states.get(boiler_timer_entity_id)
    assert state is not None
    assert float(state.state) == 45.0

    _emit_boiler(mock_vitrea_client, "02", "01", DeviceStatus.BOILER_ON, "30")
    await hass.async_block_till_done()

    state = hass.states.get(boiler_timer_entity_id)
    assert state is not None
    assert float(state.state) == 30.0


async def test_set_timer_value(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    boiler_timer_entity_id: str,
) -> None:
    """Setting the number value sends the timer command to the device."""
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": boiler_timer_entity_id, "value": 60},
        blocking=True,
    )

    mock_vitrea_client.set_timer.assert_called_once_with("02", "01", 60)


@pytest.mark.parametrize("side_effect", [OSError, TimeoutError])
async def test_set_timer_raises_on_client_error(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    boiler_timer_entity_id: str,
    side_effect: type[Exception],
) -> None:
    """Setting the timer raises HomeAssistantError when the client fails."""
    mock_vitrea_client.set_timer.side_effect = side_effect

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": boiler_timer_entity_id, "value": 60},
            blocking=True,
        )
