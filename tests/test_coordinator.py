"""Tests for the Speedport data update coordinator."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.speedport.api import (
    SpeedportAuthError,
    SpeedportConnectionError,
)
from custom_components.speedport.const import (
    CONF_LOGOUT_AFTER_FETCH,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from custom_components.speedport.coordinator import SpeedportDataCoordinator
from custom_components.speedport.models import SpeedportData, WlanDevice


def _make_coordinator(hass, options=None, data=None):
    entry = MagicMock(entry_id="entry_1")
    entry.data = data or {"host": "192.168.178.1"}
    entry.options = options or {}
    client = AsyncMock()
    return SpeedportDataCoordinator(hass, entry, client), entry, client


@pytest.mark.asyncio
async def test_coordinator_update_success_events_and_logout(hass):
    """Test successful update, update_info parsing, events, device registry, and logout."""
    coordinator, entry, client = _make_coordinator(
        hass,
        options={CONF_UPDATE_INTERVAL: 30, CONF_LOGOUT_AFTER_FETCH: True},
    )
    coordinator.data = SpeedportData(
        public_ip_v4="1.1.1.1",
        devices=[WlanDevice(mac="AA:BB:CC:DD:EE:01", hostname="OldDev")],
    )
    coordinator._last_update_check = 0.0  # force remote check=True

    new_data = SpeedportData(
        device_name="Speedport Smart 4",
        firmware_version="010139.3.5.001.0",
        serial_number="SN123",
        public_ip_v4="2.2.2.2",
        devices=[
            WlanDevice(mac="AA:BB:CC:DD:EE:01", hostname="OldDev"),
            WlanDevice(mac="AA:BB:CC:DD:EE:02", hostname="NewDev", ip="192.168.2.50"),
        ],
    )
    client.get_all_data.return_value = new_data
    client.get_update_info.return_value = {
        "status": "new_version",
        "new_version": "010139.4.0.000.0",
    }

    with patch("custom_components.speedport.coordinator.dr.async_get") as dr_get:
        result = await coordinator._async_update_data()

    assert result is new_data
    assert result.update_available is True
    assert result.latest_version == "010139.4.0.000.0"
    client.get_update_info.assert_awaited_once_with(check=True)
    client.logout.assert_awaited_once()
    dr_get.return_value.async_get_or_create.assert_called_once()

    fired_events = [call.args[0] for call in hass.bus.async_fire.call_args_list]
    assert f"{DOMAIN}_public_ip_changed" in fired_events
    assert f"{DOMAIN}_new_device" in fired_events


@pytest.mark.asyncio
async def test_coordinator_smart4_raw_fwupd_and_logout_error_ignored(hass):
    """Test fallback to raw fwupd_avail and ignored update_info/logout failures."""
    coordinator, _, client = _make_coordinator(
        hass, options={CONF_LOGOUT_AFTER_FETCH: True}
    )
    coordinator.data = None
    new_data = SpeedportData(
        raw={"fwupd_avail": "1", "fwupd_version": "010139.9.0.000.0"},
    )
    client.get_all_data.return_value = new_data
    client.get_update_info.return_value = {}
    client.logout.side_effect = RuntimeError("logout blip")

    with patch("custom_components.speedport.coordinator.dr.async_get"):
        result = await coordinator._async_update_data()

    assert result.update_available is True
    assert result.latest_version == "010139.9.0.000.0"

    # Also test exception inside get_update_info is swallowed cleanly
    client.get_update_info.side_effect = RuntimeError("update check error")
    with patch("custom_components.speedport.coordinator.dr.async_get"):
        result2 = await coordinator._async_update_data()
    assert result2 is new_data


@pytest.mark.asyncio
async def test_coordinator_auth_retry_and_error_paths(hass):
    """Test auth retry success, persistent auth failure, connection error, and generic error."""
    coordinator, _, client = _make_coordinator(hass)
    coordinator.data = None

    # 1. Auth error once -> login -> success
    recovered = SpeedportData(device_name="Speedport")
    client.get_all_data.side_effect = [SpeedportAuthError("expired"), recovered]
    client.get_update_info.return_value = {}
    with patch("custom_components.speedport.coordinator.dr.async_get"):
        res = await coordinator._async_update_data()
    assert res is recovered
    client.login.assert_awaited_once()

    # 2. Auth error persists -> ConfigEntryAuthFailed
    client.get_all_data.side_effect = [
        SpeedportAuthError("expired"),
        SpeedportAuthError("bad pw"),
    ]
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()

    # 3. Connection error -> UpdateFailedUnreachable / UpdateFailed
    client.get_all_data.side_effect = SpeedportConnectionError("timeout")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    # 4. Unexpected error -> UpdateFailed
    client.get_all_data.side_effect = ValueError("unexpected")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
