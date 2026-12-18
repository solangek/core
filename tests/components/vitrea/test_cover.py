"""Test the vitrea cover platform."""

from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

ENTITY_ID = "cover.node_01_blind_01"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_cover_entities(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_vitrea_client: MagicMock,
) -> None:
    """Test cover entities are created correctly."""
    coordinator = init_integration.runtime_data

    assert coordinator is not None
    assert coordinator.client == mock_vitrea_client
    mock_vitrea_client.status_request.assert_called()


@pytest.mark.usefixtures("init_integration")
async def test_cover_open(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
) -> None:
    """Test cover opening."""
    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": ENTITY_ID}, blocking=True
    )

    mock_vitrea_client.blind_open.assert_called_once_with("01", "01")


@pytest.mark.usefixtures("init_integration")
async def test_cover_close(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
) -> None:
    """Test cover closing."""
    await hass.services.async_call(
        "cover", "close_cover", {"entity_id": ENTITY_ID}, blocking=True
    )

    mock_vitrea_client.blind_close.assert_called_once_with("01", "01")


@pytest.mark.usefixtures("init_integration")
async def test_cover_set_position(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
) -> None:
    """Test setting cover position."""
    await hass.services.async_call(
        "cover",
        "set_cover_position",
        {"entity_id": ENTITY_ID, "position": 75},
        blocking=True,
    )

    mock_vitrea_client.blind_percent.assert_called_once_with("01", "01", 75)


@pytest.mark.usefixtures("init_integration")
async def test_cover_stop(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
) -> None:
    """Test stopping cover movement."""
    await hass.services.async_call(
        "cover", "stop_cover", {"entity_id": ENTITY_ID}, blocking=True
    )

    mock_vitrea_client.blind_stop.assert_called_once_with("01", "01")


@pytest.mark.usefixtures("init_integration")
async def test_cover_device_info(
    entity_registry: er.EntityRegistry,
) -> None:
    """Test cover unique id is set correctly."""
    entity_entry = entity_registry.async_get(ENTITY_ID)

    assert entity_entry is not None
    assert entity_entry.unique_id == "01_01"


@pytest.mark.usefixtures("init_integration")
@pytest.mark.parametrize("side_effect", [OSError, TimeoutError])
@pytest.mark.parametrize(
    ("service", "service_data", "client_method", "expected_args"),
    [
        ("open_cover", {}, "blind_open", ("01", "01")),
        ("close_cover", {}, "blind_close", ("01", "01")),
        ("set_cover_position", {"position": 75}, "blind_percent", ("01", "01", 75)),
        ("stop_cover", {}, "blind_stop", ("01", "01")),
    ],
)
async def test_cover_action_raises_on_client_error(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    service: str,
    service_data: dict[str, int],
    client_method: str,
    expected_args: tuple[str | int, ...],
    side_effect: type[Exception],
) -> None:
    """Cover actions raise HomeAssistantError when the client fails."""
    getattr(mock_vitrea_client, client_method).side_effect = side_effect

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "cover",
            service,
            {"entity_id": ENTITY_ID, **service_data},
            blocking=True,
        )

    getattr(mock_vitrea_client, client_method).assert_called_once_with(*expected_args)


async def test_cover_position_no_coordinator_data(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Test cover position returns None when coordinator has no data."""
    entity = hass.data["entity_components"]["cover"].get_entity(ENTITY_ID)
    assert entity is not None

    coordinator = init_integration.runtime_data
    coordinator.data = None

    assert entity.current_cover_position is None


async def test_cover_position_entity_not_in_data(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Test cover position returns None when entity not in coordinator data."""
    entity = hass.data["entity_components"]["cover"].get_entity(ENTITY_ID)
    assert entity is not None

    coordinator = init_integration.runtime_data
    coordinator.data = {"99_99": {"position": 50}}

    assert entity.current_cover_position is None
