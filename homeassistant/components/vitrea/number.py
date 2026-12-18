"""Number platform for Vitrea integration."""

import logging
from typing import Any, override

from homeassistant.components.number import NumberDeviceClass, NumberEntity
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VitreaCoordinator
from .models import VitreaConfigEntry

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VitreaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up number (timer) entities from a config entry."""
    coordinator = entry.runtime_data

    def add_new_timer_entity(device_key: str, data: dict[str, Any]) -> None:
        """Add a new timer entity discovered after setup."""
        _LOGGER.debug("Adding new timer entity: %s", device_key)
        async_add_entities([VitreaTimerControl(coordinator, device_key, data)])

    coordinator.set_entity_add_callback("number", add_new_timer_entity)


class VitreaTimerControl(CoordinatorEntity[VitreaCoordinator], NumberEntity):
    """Representation of a Vitrea boiler timer control."""

    _attr_has_entity_name = True
    _attr_native_min_value = 0
    _attr_native_max_value = 120  # Vitrea boiler timer maximum, in minutes
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_device_class = NumberDeviceClass.DURATION

    def __init__(
        self,
        coordinator: VitreaCoordinator,
        device_key: str,
        data: dict[str, Any],
    ) -> None:
        """Initialize the timer control."""
        super().__init__(coordinator)
        self._device_key = device_key
        self._node = data["node"]
        self._key = data["key"]
        self._attr_unique_id = f"{device_key}_timer"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._node)},
            name=f"Node {self._node}",
            manufacturer="Vitrea",
        )
        self._attr_name = f"Timer {self._key}"

    @property
    @override
    def native_value(self) -> float | None:
        """Return the current boiler timer value in minutes."""
        if self.coordinator.data and self._device_key in self.coordinator.data:
            timer = self.coordinator.data[self._device_key].get("timer")
            if timer is not None:
                return float(timer)
        return None

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Set the boiler timer duration in minutes."""
        minutes = int(value)
        _LOGGER.debug(
            "Setting timer to %d minutes for %s/%s", minutes, self._node, self._key
        )
        try:
            await self.coordinator.client.set_timer(self._node, self._key, minutes)
        except (OSError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err
