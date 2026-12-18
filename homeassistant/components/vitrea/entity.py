"""Base entity for Vitrea integration."""

from collections.abc import Awaitable, Callable
from typing import Any

from vitreaclient import DeviceStatus

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VitreaCoordinator
from .models import VitreaConfigEntry


class VitreaEntity(CoordinatorEntity[VitreaCoordinator]):
    """Base entity for a key on a Vitrea node."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: VitreaCoordinator, device_key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._device_key = device_key
        self._node = self._device_data["node"]
        self._key = self._device_data["key"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._node)},
            name=f"Node {self._node}",
            manufacturer="Vitrea",
        )

    @property
    def _device_data(self) -> dict[str, Any]:
        """Return the last data received for this device."""
        return self.coordinator.data[self._device_key]

    async def _async_send(
        self, command: Callable[..., Awaitable[None]], *args: int
    ) -> None:
        """Send a command for this device to the Vitrea box."""
        try:
            if not self.coordinator.client.is_connected():
                raise ConnectionError("Not connected to the Vitrea box")
            await command(self._node, self._key, *args)
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err


@callback
def async_setup_vitrea_entities(
    entry: VitreaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    entity_class: type[VitreaEntity],
    statuses: set[DeviceStatus],
) -> None:
    """Add entities for devices reporting these statuses, now and in the future."""
    coordinator = entry.runtime_data
    known_devices: set[str] = set()

    @callback
    def async_add_new_devices() -> None:
        new_devices = [
            device_key
            for device_key, device_data in coordinator.data.items()
            if device_data["status"] in statuses and device_key not in known_devices
        ]
        if new_devices:
            known_devices.update(new_devices)
            async_add_entities(
                entity_class(coordinator, device_key) for device_key in new_devices
            )

    async_add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(async_add_new_devices))
