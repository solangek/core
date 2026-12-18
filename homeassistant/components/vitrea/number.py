"""Number platform for Vitrea integration."""

from typing import override

from vitreaclient import DeviceStatus

from homeassistant.components.number import NumberDeviceClass, NumberEntity
from homeassistant.const import UnitOfTime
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
    """Set up number (timer) entities from a config entry."""
    async_setup_vitrea_entities(
        entry,
        async_add_entities,
        VitreaTimerControl,
        {DeviceStatus.BOILER_ON, DeviceStatus.BOILER_OFF},
    )


class VitreaTimerControl(VitreaEntity, NumberEntity):
    """Representation of a Vitrea boiler timer control."""

    _attr_native_min_value = 0
    _attr_native_max_value = 120  # Vitrea boiler timer maximum, in minutes
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_device_class = NumberDeviceClass.DURATION

    def __init__(self, coordinator: VitreaCoordinator, device_key: str) -> None:
        """Initialize the timer control."""
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{device_key}_timer"
        self._attr_name = f"Timer {self._key}"

    @property
    @override
    def native_value(self) -> float | None:
        """Return the current boiler timer value in minutes."""
        return self._device_data.get("timer")

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Set the boiler timer duration in minutes."""
        await self._async_send(self.coordinator.client.set_timer, int(value))
