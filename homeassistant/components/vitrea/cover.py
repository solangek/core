"""Cover platform for Vitrea integration."""

from typing import Any, override

from vitreaclient import DeviceStatus

from homeassistant.components.cover import (
    CoverEntity,
    CoverEntityFeature,
    CoverServiceArgument,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import VitreaCoordinator
from .entity import VitreaEntity, async_setup_vitrea_entities
from .models import VitreaConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VitreaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up cover entities from a config entry."""
    async_setup_vitrea_entities(
        entry, async_add_entities, VitreaCover, {DeviceStatus.BLIND}
    )


class VitreaCover(VitreaEntity, CoverEntity):
    """Representation of a Vitrea cover."""

    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )
    _attr_assumed_state = True

    def __init__(self, coordinator: VitreaCoordinator, device_key: str) -> None:
        """Initialize the cover."""
        super().__init__(coordinator, device_key)
        self._attr_unique_id = device_key
        self._attr_name = f"Blind {self._key}"

    @property
    @override
    def current_cover_position(self) -> int | None:
        """Return current position of cover."""
        return self._device_data.get("position")

    @property
    @override
    def is_closed(self) -> bool:
        """Return if the cover is closed."""
        return self.current_cover_position == 0

    @override
    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        await self._async_send(self.coordinator.client.blind_open)

    @override
    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        await self._async_send(self.coordinator.client.blind_close)

    @override
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Set the cover position."""
        await self._async_send(
            self.coordinator.client.blind_percent, kwargs[CoverServiceArgument.POSITION]
        )

    @override
    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the cover."""
        await self._async_send(self.coordinator.client.blind_stop)
