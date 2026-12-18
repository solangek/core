"""DataUpdateCoordinator for Vitrea integration."""

from collections.abc import Callable
from datetime import timedelta
import logging
from typing import Any, override

from vitreaclient import DeviceStatus, VitreaClient, VitreaResponse

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .models import VitreaConfigEntry

_LOGGER = logging.getLogger(__name__)

# Map device status to platform names
DEVICE_STATUS_TO_PLATFORM = {
    DeviceStatus.BLIND: "cover",
    # Add more mappings as needed
    DeviceStatus.SWITCH_ON: "switch",
    DeviceStatus.SWITCH_OFF: "switch",
    DeviceStatus.BOILER_ON: "switch",
    DeviceStatus.BOILER_OFF: "switch",
}


class VitreaCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinator to manage Vitrea device data and dynamic entity discovery."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: VitreaClient,
        config_entry: VitreaConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        # Use a longer update interval since we're primarily event-driven
        # This serves as a fallback to ensure we don't lose connection
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=5),  # Fallback polling
            config_entry=config_entry,
        )
        self.client = client
        self._discovered_entities: set[str] = set()
        # Store callbacks by platform type
        self._entity_add_callbacks: dict[
            str, Callable[[str, dict[str, Any]], None]
        ] = {}

        # Set up event listeners for real-time updates
        self._unsubscribe_status = self.client.on(
            VitreaResponse.STATUS, self._handle_status_event
        )

    def set_entity_add_callback(
        self, platform: str, entity_callback: Callable[[str, dict[str, Any]], None]
    ) -> None:
        """Set callback to add new entities dynamically for a specific platform."""
        self._entity_add_callbacks[platform] = entity_callback

    @callback
    def _handle_status_event(self, event: Any) -> None:
        """Handle real-time status updates from Vitrea."""
        # Determine platform type from device status
        platform = DEVICE_STATUS_TO_PLATFORM.get(event.status)
        if not platform:
            _LOGGER.debug("Unhandled device status: %s", event.status)
            return

        entity_id = f"{event.node}_{event.key}"

        # Update existing entity data
        if not self.data:
            self.data = {}

        # Store platform-specific data
        entity_data = {
            "node": event.node,
            "key": event.key,
            "status": event.status,
            "platform": platform,
        }

        if event.status == DeviceStatus.BLIND:
            entity_data["position"] = int(event.data)
        elif event.status in (DeviceStatus.SWITCH_ON, DeviceStatus.SWITCH_OFF):
            entity_data["state"] = event.status == DeviceStatus.SWITCH_ON
        elif event.status in (DeviceStatus.BOILER_ON, DeviceStatus.BOILER_OFF):
            entity_data["state"] = event.status == DeviceStatus.BOILER_ON
            # BOILER_OFF carries no timer parameter, so treat it as 0 minutes
            entity_data["timer"] = int(event.data) if event.data is not None else 0

        self.data[entity_id] = entity_data

        # Handle new entity discovery
        if entity_id not in self._discovered_entities:
            self._discovered_entities.add(entity_id)
            _LOGGER.debug("New %s entity discovered: %s", platform, entity_id)

            # Notify appropriate platform to add new entity
            platform_callback = self._entity_add_callbacks.get(platform)
            if platform_callback:
                platform_callback(entity_id, self.data[entity_id])
            else:
                _LOGGER.warning("No callback registered for platform %s", platform)

        # Notify all listeners of the data update
        self.async_set_updated_data(self.data)

    @override
    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Fetch data from Vitrea (fallback polling)."""
        try:
            # Request status update - this triggers status events
            await self.client.status_request()

        except (ConnectionError, TimeoutError) as err:
            raise UpdateFailed(f"Error communicating with Vitrea: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Vitrea API error: {err}") from err

        # Return current data - updated via events
        return self.data or {}

    async def async_setup(self) -> None:
        """Set up the coordinator."""
        try:
            await self.client.connect()
        except (ConnectionError, TimeoutError, OSError) as err:
            _LOGGER.error("Failed to setup Vitrea coordinator: %s", err)
            raise

    @override
    async def async_shutdown(self) -> None:
        """Clean up the coordinator."""
        try:
            if self._unsubscribe_status:
                self._unsubscribe_status()
            if hasattr(self.client, "disconnect"):
                await self.client.disconnect()
        except (ConnectionError, TimeoutError, OSError) as err:
            _LOGGER.warning("Error disconnecting Vitrea client: %s", err)

    @callback
    def create_timer_entity(self, data: dict[str, Any]) -> None:
        """Create a boiler timer entity, tracked separately from its switch.

        A boiler shares its "{node}_{key}" identifier with its switch entity, so
        the timer is deduplicated under a distinct key to avoid colliding with it.
        """
        device_key = f"{data['node']}_{data['key']}"
        timer_key = f"{device_key}_timer"

        if timer_key in self._discovered_entities:
            return

        platform_callback = self._entity_add_callbacks.get("number")
        if platform_callback is None:
            _LOGGER.warning("No callback registered for platform number")
            return

        self._discovered_entities.add(timer_key)
        _LOGGER.debug("Creating timer entity: %s", timer_key)
        platform_callback(device_key, data)
