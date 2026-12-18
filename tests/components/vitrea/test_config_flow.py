"""Test the Vitrea config flow."""

import asyncio
from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.components.vitrea.const import DOMAIN
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

parametrize_connection_errors = pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        pytest.param(ConnectionError, "cannot_connect", id="cannot_connect"),
        pytest.param(TimeoutError, "timeout_connect", id="timeout"),
        pytest.param(Exception("Unexpected error"), "unknown", id="unknown"),
    ],
)


async def test_form(hass: HomeAssistant, mock_vitrea_client) -> None:
    """Test we get the form."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    with (
        patch(
            "homeassistant.components.vitrea.config_flow.VitreaClient",
            return_value=mock_vitrea_client,
        ),
        patch(
            "homeassistant.components.vitrea.async_setup_entry",
            return_value=None,
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_HOST: "192.168.1.100",
                CONF_PORT: 3000,
            },
        )
        await hass.async_block_till_done()

    assert result2["type"] is FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Vitrea (192.168.1.100)"
    assert result2["data"] == {
        CONF_HOST: "192.168.1.100",
        CONF_PORT: 3000,
    }


@parametrize_connection_errors
async def test_form_error_recovery(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    side_effect: type[Exception] | Exception,
    error: str,
) -> None:
    """Test the user flow shows connection errors and can recover from them."""
    user_input = {CONF_HOST: "192.168.1.100", CONF_PORT: 3000}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    mock_vitrea_client.connect.side_effect = side_effect

    with (
        patch(
            "homeassistant.components.vitrea.config_flow.VitreaClient",
            return_value=mock_vitrea_client,
        ),
        patch(
            "homeassistant.components.vitrea.async_setup_entry",
            return_value=None,
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": error}

        mock_vitrea_client.connect.side_effect = None
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == user_input


async def test_form_gives_up_connecting(
    hass: HomeAssistant, mock_vitrea_client: MagicMock
) -> None:
    """The form shows an error when the client keeps trying to connect."""
    user_input = {CONF_HOST: "192.168.1.100", CONF_PORT: 3000}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    mock_vitrea_client.connect.side_effect = asyncio.Event().wait
    with (
        patch(
            "homeassistant.components.vitrea.config_flow.VitreaClient",
            return_value=mock_vitrea_client,
        ),
        patch(
            "homeassistant.components.vitrea.async_setup_entry",
            return_value=None,
        ),
    ):
        with patch("homeassistant.components.vitrea.config_flow.CONNECT_TIMEOUT", 0):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], user_input
            )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "timeout_connect"}
        mock_vitrea_client.disconnect.assert_awaited_once()

        mock_vitrea_client.connect.side_effect = None
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_form_already_configured(hass: HomeAssistant) -> None:
    """Test we handle duplicate entries."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_HOST: "192.168.1.100",
            CONF_PORT: 3000,
        },
        unique_id="192.168.1.100",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    with patch(
        "homeassistant.components.vitrea.config_flow.VitreaClient",
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_HOST: "192.168.1.100",
                CONF_PORT: 3000,
            },
        )

    assert result2["type"] is FlowResultType.ABORT
    assert result2["reason"] == "already_configured"


async def test_reconfigure_flow(
    hass: HomeAssistant, mock_vitrea_client, mock_config_entry: MockConfigEntry
) -> None:
    """Test reconfigure flow."""
    mock_config_entry.add_to_hass(hass)

    result = await mock_config_entry.start_reconfigure_flow(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    with (
        patch(
            "homeassistant.components.vitrea.config_flow.VitreaClient",
            return_value=mock_vitrea_client,
        ),
        patch(
            "homeassistant.components.vitrea.async_setup_entry",
            return_value=None,
        ),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_HOST: "192.168.1.200",
                CONF_PORT: 4000,
            },
        )
        await hass.async_block_till_done()

    assert result2["type"] is FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {
        CONF_HOST: "192.168.1.200",
        CONF_PORT: 4000,
    }


@parametrize_connection_errors
async def test_reconfigure_flow_error_recovery(
    hass: HomeAssistant,
    mock_vitrea_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    side_effect: type[Exception] | Exception,
    error: str,
) -> None:
    """Test the reconfigure flow shows connection errors and can recover from them."""
    user_input = {CONF_HOST: "192.168.1.200", CONF_PORT: 4000}
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)

    mock_vitrea_client.connect.side_effect = side_effect

    with (
        patch(
            "homeassistant.components.vitrea.config_flow.VitreaClient",
            return_value=mock_vitrea_client,
        ),
        patch(
            "homeassistant.components.vitrea.async_setup_entry",
            return_value=None,
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": error}

        mock_vitrea_client.connect.side_effect = None
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == user_input
