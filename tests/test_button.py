"""Tests for the Speedport button platform."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.speedport.button import (
    BUTTONS,
    SpeedportButton,
    async_setup_entry,
)
from custom_components.speedport.const import DATA_CLIENT, DATA_COORDINATOR, DOMAIN


@pytest.mark.asyncio
async def test_button_setup_and_press(hass: HomeAssistant):
    """Test button platform setup and pressing every button."""
    entry = MagicMock(entry_id="test_entry")
    entry.data = {"host": "192.168.178.1"}

    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.async_request_refresh = AsyncMock()
    client = AsyncMock()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        DATA_COORDINATOR: coordinator,
        DATA_CLIENT: client,
    }

    added: list[SpeedportButton] = []
    await async_setup_entry(hass, entry, lambda ents: added.extend(ents))

    assert len(added) == len(BUTTONS)
    by_key = {b.entity_description.key: b for b in added}
    assert by_key["refresh"].unique_id == "test_entry_refresh"

    await by_key["refresh"].async_press()
    coordinator.async_request_refresh.assert_awaited_once()

    await by_key["reboot"].async_press()
    client.reboot.assert_awaited_once()

    await by_key["reconnect"].async_press()
    client.reconnect.assert_awaited_once()
    assert coordinator.async_request_refresh.await_count == 2

    await by_key["wps_on"].async_press()
    client.wps_on.assert_awaited_once()
    assert coordinator.async_request_refresh.await_count == 3
