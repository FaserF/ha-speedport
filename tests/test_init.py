"""Tests for the Speedport integration setup, unload, and services."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant

from custom_components.speedport import (
    _async_update_listener,
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.speedport.api import SpeedportAuthError, SpeedportConnectionError
from custom_components.speedport.const import (
    DATA_CLIENT,
    DATA_COORDINATOR,
    DOMAIN,
    SERVICE_GENERATE_REPORT,
    SERVICE_GET_RAW_DATA,
    SERVICE_REBOOT,
    SERVICE_RECONNECT,
    SERVICE_WPS_ON,
)
from custom_components.speedport.frontend.panel import (
    PANEL_ELEMENT,
    PANEL_URL_PATH,
    async_setup_panel,
)
from custom_components.speedport.models import SpeedportData, WlanDevice


@pytest.mark.asyncio
async def test_async_setup_and_entry_lifecycle(hass: HomeAssistant) -> None:
    """Test async_setup, async_setup_entry, initial sync branches, update listener, and unload."""
    assert await async_setup(hass, {}) is True

    entry = MagicMock(entry_id="entry_1")
    entry.data = {"host": "192.0.2.1", "password": "secret", "use_https": False}
    entry.options = {}
    scheduled_coros = []
    entry.async_create_background_task = lambda _hass, coro, _name: (
        scheduled_coros.append(coro)
    )
    entry.async_on_unload = MagicMock()
    entry.async_start_reauth = MagicMock()

    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    hass.config_entries.async_reload = AsyncMock()
    hass.services.has_service = MagicMock(return_value=False)

    registered_services = {}

    def _capture_register(domain: str, service: str, handler: Any, **_kwargs: Any) -> None:
        registered_services[service] = handler

    def _capture_admin(_hass: Any, domain: str, service: str, handler: Any, **_kwargs: Any) -> None:
        registered_services[service] = handler

    hass.services.async_register = MagicMock(side_effect=_capture_register)

    mock_client = AsyncMock()
    mock_coord = MagicMock()
    mock_coord.async_refresh = AsyncMock()
    mock_coord.data = SpeedportData(
        device_name="Speedport Smart 4",
        firmware_version="010139.3.5.001.0",
        serial_number="SN123",
        online_status="online",
        dsl_link_status="online",
        public_ip_v4="1.2.3.4",
        public_ip_v6="2001:db8::1",
        inet_uptime="2026-01-01 12:00:00",
        use_wlan=True,
        wlan_guest_active=False,
        devices=[
            WlanDevice(
                mac="02:00:00:00:00:01", hostname="Phone", ip="192.0.2.10", type="wlan"
            )
        ],
        raw={"device_name": "Speedport Smart 4", "password": "hidden"},
    )

    with (
        patch("custom_components.speedport.aiohttp_client.async_create_clientsession"),
        patch("custom_components.speedport.SpeedportClient", return_value=mock_client),
        patch(
            "custom_components.speedport.SpeedportDataCoordinator",
            return_value=mock_coord,
        ),
        patch(
            "custom_components.speedport.async_register_admin_service",
            side_effect=_capture_admin,
        ),
    ):
        assert await async_setup_entry(hass, entry) is True

    assert set(registered_services) == {
        SERVICE_REBOOT,
        SERVICE_RECONNECT,
        SERVICE_WPS_ON,
        SERVICE_GET_RAW_DATA,
        SERVICE_GENERATE_REPORT,
        "create_backup",
    }

    # 1. Run initial sync coroutine: success
    assert len(scheduled_coros) == 1
    await scheduled_coros[0]
    mock_client.login.assert_awaited_once()
    mock_coord.async_refresh.assert_awaited_once()

    # 2. Test service handlers with entry_id and default single-entry lookup
    call_with_id = MagicMock(data={"entry_id": "entry_1"})
    await registered_services[SERVICE_REBOOT](call_with_id)
    mock_client.reboot.assert_awaited_once()
    await registered_services[SERVICE_RECONNECT](call_with_id)
    mock_client.reconnect.assert_awaited_once()
    await registered_services[SERVICE_WPS_ON](call_with_id)
    mock_client.wps_on.assert_awaited_once()

    call_no_id = MagicMock(data={})
    raw_resp = await registered_services[SERVICE_GET_RAW_DATA](call_no_id)
    assert raw_resp["password"] == "**REDACTED**"

    report_resp = await registered_services[SERVICE_GENERATE_REPORT](call_no_id)
    assert "Speedport Smart 4" in report_resp["report"]
    assert "Phone" in report_resp["report"]

    # Service validation errors: missing entry_id with multiple entries, unknown entry_id, no coordinator.data
    hass.data[DOMAIN]["entry_2"] = {
        DATA_CLIENT: AsyncMock(),
        DATA_COORDINATOR: MagicMock(data=None),
    }
    with pytest.raises(vol.Invalid):
        await registered_services[SERVICE_GET_RAW_DATA](call_no_id)
    with pytest.raises(vol.Invalid):
        await registered_services[SERVICE_GENERATE_REPORT](call_no_id)
    with pytest.raises(vol.Invalid):
        await registered_services[SERVICE_GET_RAW_DATA](
            MagicMock(data={"entry_id": "missing"})
        )
    with pytest.raises(vol.Invalid):
        await registered_services[SERVICE_GENERATE_REPORT](
            MagicMock(data={"entry_id": "missing"})
        )

    assert (
        await registered_services[SERVICE_GET_RAW_DATA](
            MagicMock(data={"entry_id": "entry_2"})
        )
        == {}
    )
    assert await registered_services[SERVICE_GENERATE_REPORT](
        MagicMock(data={"entry_id": "entry_2"})
    ) == {"report": "No data available"}

    # Update listener
    await _async_update_listener(hass, entry)
    hass.config_entries.async_reload.assert_awaited_once_with("entry_1")

    # Unload both entries so services are removed on last unload
    assert await async_unload_entry(hass, entry) is True
    mock_client.close.assert_awaited_once()
    assert not hass.services.async_remove.called

    entry2 = MagicMock(entry_id="entry_2")
    assert await async_unload_entry(hass, entry2) is True
    assert hass.services.async_remove.call_count == 5


@pytest.mark.asyncio
async def test_initial_sync_auth_and_connection_errors(hass: HomeAssistant) -> None:
    """Test _async_initial_sync handles auth failure (starts reauth) and connection failure."""
    entry = MagicMock(entry_id="entry_err")
    entry.data = {"host": "192.0.2.1", "password": "bad"}
    scheduled = []
    entry.async_create_background_task = lambda _h, coro, _n: scheduled.append(coro)
    entry.async_start_reauth = MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.services.has_service = MagicMock(return_value=True)

    mock_client = AsyncMock()
    mock_client.login.side_effect = SpeedportAuthError("bad pw")
    with (
        patch("custom_components.speedport.aiohttp_client.async_create_clientsession"),
        patch("custom_components.speedport.SpeedportClient", return_value=mock_client),
        patch("custom_components.speedport.SpeedportDataCoordinator"),
    ):
        await async_setup_entry(hass, entry)
    await scheduled[0]
    entry.async_start_reauth.assert_called_once_with(hass)

    scheduled.clear()
    mock_client.login.side_effect = SpeedportConnectionError("unreachable")
    with (
        patch("custom_components.speedport.aiohttp_client.async_create_clientsession"),
        patch("custom_components.speedport.SpeedportClient", return_value=mock_client),
        patch("custom_components.speedport.SpeedportDataCoordinator"),
    ):
        await async_setup_entry(hass, entry)
    await scheduled[0]


@pytest.mark.asyncio
async def test_frontend_panel_setup(hass: HomeAssistant) -> None:
    """Test frontend panel registration delegates to panel_loader."""
    with patch(
        "custom_components.speedport.frontend.panel.async_setup_ha_panel_frontend",
        new=AsyncMock(return_value=lambda: None),
    ) as setup_panel:
        unsub = await async_setup_panel(hass, show_in_sidebar=True)

    assert callable(unsub)
    setup_panel.assert_awaited_once()
    kwargs = setup_panel.call_args.kwargs
    assert kwargs["url_path"] == PANEL_URL_PATH
    assert kwargs["element"] == PANEL_ELEMENT
    assert kwargs["show_in_sidebar"] is True
