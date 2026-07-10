"""Switch platform for Vitrea integration."""

import logging
from typing import Any

from vitreaclient import DeviceStatus

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VitreaCoordinator
from .models import VitreaConfigEntry

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VitreaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switch entities from a config entry."""
    coordinator = entry.runtime_data

    def add_new_switch_entity(entity_id: str, data: dict[str, Any]) -> None:
        """Add a new switch entity discovered after setup."""
        if data.get("status") in (DeviceStatus.BOILER_ON, DeviceStatus.BOILER_OFF):
            coordinator.create_timer_entity(data)
        _LOGGER.info("Adding new switch entity: %s", entity_id)
        new_entity = VitreaSwitch(coordinator, entity_id, data)
        async_add_entities([new_entity])

    coordinator.set_entity_add_callback("switch", add_new_switch_entity)


class VitreaSwitch(CoordinatorEntity[VitreaCoordinator], SwitchEntity):
    """Representation of a Vitrea switch."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: VitreaCoordinator, entity_id: str, data: dict[str, Any]
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)

        self._entity_id = entity_id
        self._node = data["node"]
        self._key = data["key"]
        self._attr_unique_id = entity_id

        # Modern naming pattern with device info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._node)},
            name=f"Node {self._node}",
            manufacturer="Vitrea",
        )

        # For switches, use descriptive names
        self._attr_name = f"Switch {self._key}"

    @property
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        if self.coordinator.data and self._entity_id in self.coordinator.data:
            return self.coordinator.data[self._entity_id].get("state", False)
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        _LOGGER.debug("turn_on switch %s/%s", self._node, self._key)

        try:
            await self.coordinator.client.key_on(self._node, self._key)
        except (OSError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        _LOGGER.debug("turn_off switch %s/%s", self._node, self._key)

        try:
            await self.coordinator.client.key_off(self._node, self._key)
        except (OSError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err
