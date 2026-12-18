"""Config flow for Vitrea integration."""

import asyncio
import logging
from typing import Any, override

import probatio
from vitreaclient import VitreaClient

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import CONNECT_TIMEOUT, DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)


class VitreaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Vitrea."""

    VERSION = 1
    MINOR_VERSION = 1

    async def _async_test_connection(self, host: str, port: int) -> dict[str, str]:
        """Return the errors from connecting to the Vitrea box."""
        client = VitreaClient(host, port)
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                await client.connect()
        except ConnectionError:
            return {"base": "cannot_connect"}
        except TimeoutError:
            return {"base": "timeout_connect"}
        except Exception:  # Allowed in config flow
            _LOGGER.exception("Unexpected exception connecting to Vitrea")
            return {"base": "unknown"}
        finally:
            await client.disconnect()
        return {}

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input[CONF_PORT]

            self._async_abort_entries_match({CONF_HOST: host})

            errors = await self._async_test_connection(host, port)
            if not errors:
                return self.async_create_entry(
                    title=f"Vitrea ({host})",
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_HOST): str,
                    probatio.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the integration."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input[CONF_PORT]

            errors = await self._async_test_connection(host, port)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=user_input,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
                    probatio.Optional(
                        CONF_PORT, default=entry.data.get(CONF_PORT, DEFAULT_PORT)
                    ): int,
                }
            ),
            errors=errors,
        )
