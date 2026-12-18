"""The vitrea integration."""

from vitreaclient import VitreaClient

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .coordinator import VitreaCoordinator
from .models import VitreaConfigEntry

_PLATFORMS = [Platform.COVER, Platform.NUMBER, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: VitreaConfigEntry) -> None:
    """Set up vitrea from a config entry."""
    client = VitreaClient(entry.data[CONF_HOST], entry.data[CONF_PORT])
    coordinator = VitreaCoordinator(hass, client, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: VitreaConfigEntry) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, _PLATFORMS)
