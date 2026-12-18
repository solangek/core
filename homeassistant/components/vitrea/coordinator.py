"""DataUpdateCoordinator for Vitrea integration."""

import asyncio
from datetime import timedelta
import logging
from typing import Any, override

from vitreaclient import DeviceStatus, VitreaClient, VitreaResponse

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from .const import CONNECT_TIMEOUT, DOMAIN
from .models import VitreaConfigEntry

_LOGGER = logging.getLogger(__name__)

RECONNECT_CHECK_INTERVAL = 30


class VitreaCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinator to manage Vitrea device data."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: VitreaClient,
        config_entry: VitreaConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            # The box pushes changes, polling only catches lost connections
            update_interval=timedelta(minutes=5),
            config_entry=config_entry,
        )
        self.client = client
        self.data = {}
        client.on(VitreaResponse.STATUS, self._handle_status_event)

    @callback
    def _handle_status_event(self, event: Any) -> None:
        """Handle real-time status updates from Vitrea."""
        device_data = {"node": event.node, "key": event.key, "status": event.status}

        if event.status == DeviceStatus.BLIND:
            device_data["position"] = int(event.data)
        elif event.status in (DeviceStatus.SWITCH_ON, DeviceStatus.SWITCH_OFF):
            device_data["state"] = event.status == DeviceStatus.SWITCH_ON
        elif event.status in (DeviceStatus.BOILER_ON, DeviceStatus.BOILER_OFF):
            device_data["state"] = event.status == DeviceStatus.BOILER_ON
            # BOILER_OFF carries no timer parameter, so treat it as 0 minutes
            device_data["timer"] = float(event.data or 0)
        else:
            _LOGGER.debug("Unhandled device status: %s", event.status)
            return

        self.data[f"{event.node}_{event.key}"] = device_data
        self.async_set_updated_data(self.data)

    @override
    async def _async_setup(self) -> None:
        """Connect to the Vitrea box."""
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                await self.client.connect()
        except OSError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="communication_error"
            ) from err

    @override
    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Request the status of all devices, which arrives as status events."""
        if not self.client.is_connected():
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                retry_after=RECONNECT_CHECK_INTERVAL,
            )
        try:
            await self.client.status_request()
        except OSError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="communication_error"
            ) from err
        return self.data

    @override
    async def async_shutdown(self) -> None:
        """Stop listening and disconnect from the Vitrea box."""
        await super().async_shutdown()
        self.client.off(VitreaResponse.STATUS, self._handle_status_event)
        try:
            await self.client.disconnect()
        except OSError as err:
            _LOGGER.warning("Error disconnecting Vitrea client: %s", err)
