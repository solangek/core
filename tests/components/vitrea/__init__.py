"""Tests for the vitrea integration."""

from unittest.mock import MagicMock

from vitreaclient import DeviceStatus, VitreaResponse
from vitreaclient.api import VitreaResponseObject


def emit_status(
    client: MagicMock, node: str, key: str, status: DeviceStatus, data: str | None
) -> None:
    """Push a status event to the integration, as the box does."""
    client.emitter.emit(
        VitreaResponse.STATUS,
        VitreaResponseObject(
            type=VitreaResponse.STATUS, node=node, key=key, status=status, data=data
        ),
    )
