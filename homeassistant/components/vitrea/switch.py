"""Switch platform for Vitrea integration."""

from typing import Any, override

from vitreaclient import DeviceStatus

from homeassistant.components.switch import SwitchEntity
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
    """Set up switch entities from a config entry."""
    async_setup_vitrea_entities(
        entry,
        async_add_entities,
        VitreaSwitch,
        {
            DeviceStatus.SWITCH_ON,
            DeviceStatus.SWITCH_OFF,
            DeviceStatus.BOILER_ON,
            DeviceStatus.BOILER_OFF,
        },
    )


class VitreaSwitch(VitreaEntity, SwitchEntity):
    """Representation of a Vitrea switch."""

    def __init__(self, coordinator: VitreaCoordinator, device_key: str) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, device_key)
        self._attr_unique_id = device_key
        self._attr_name = f"Switch {self._key}"

    @property
    @override
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        return self._device_data.get("state")

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self._async_send(self.coordinator.client.key_on)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self._async_send(self.coordinator.client.key_off)
