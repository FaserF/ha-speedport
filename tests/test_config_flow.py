"""Tests for the Speedport config and options flow."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.speedport.api import SpeedportAuthError, SpeedportConnectionError
from custom_components.speedport.config_flow import (
    SpeedportConfigFlow,
    SpeedportOptionsFlow,
)
from custom_components.speedport.const import (
    CONF_ENABLE_DEVICE_TRACKER,
    CONF_HOST,
    CONF_LOGOUT_AFTER_FETCH,
    CONF_PASSWORD,
    CONF_UPDATE_INTERVAL,
    CONF_USE_HTTPS,
)
from custom_components.speedport.models import SpeedportData


def _make_flow(hass):
    flow = SpeedportConfigFlow()
    flow.hass = hass
    flow.context = {}
    return flow


@pytest.mark.asyncio
async def test_user_flow_discovery_and_errors(hass):
    """Test initial user form with discovery, auth error, and connection error."""
    flow = _make_flow(hass)

    with (
        patch(
            "custom_components.speedport.config_flow.async_get_lan_gateways",
            new=AsyncMock(return_value=["192.0.2.1"]),
        ),
        patch(
            "custom_components.speedport.config_flow.probe_candidate_hosts",
            new=AsyncMock(return_value="192.0.2.1"),
        ),
    ):
        res = await flow.async_step_user(None)
    assert res["type"] == "form"
    assert res["step_id"] == "user"

    # Auth error
    mock_client = AsyncMock()
    mock_client.login.side_effect = SpeedportAuthError("bad pw")
    with (
        patch(
            "custom_components.speedport.config_flow.aiohttp_client.async_create_clientsession"
        ),
        patch(
            "custom_components.speedport.config_flow.SpeedportClient",
            return_value=mock_client,
        ),
    ):
        res_auth = await flow.async_step_user(
            {CONF_HOST: "192.0.2.1/", CONF_PASSWORD: "wrong"}
        )
    assert res_auth["errors"] == {"base": "invalid_auth"}

    # Connection error
    mock_client.login.side_effect = SpeedportConnectionError("timeout")
    with (
        patch(
            "custom_components.speedport.config_flow.aiohttp_client.async_create_clientsession"
        ),
        patch(
            "custom_components.speedport.config_flow.SpeedportClient",
            return_value=mock_client,
        ),
    ):
        res_conn = await flow.async_step_user(
            {CONF_HOST: "http://192.0.2.1:8080", CONF_PASSWORD: "pw"}
        )
    assert res_conn["errors"] == {"base": "cannot_connect"}


@pytest.mark.asyncio
async def test_user_flow_success_and_discovery_steps(hass):
    """Test user flow success with HTTPS URL and DHCP/SSDP discovery steps."""
    flow = _make_flow(hass)
    mock_client = AsyncMock()
    mock_client.use_https = True
    mock_client.get_all_data.return_value = SpeedportData(
        device_name="Speedport Smart 4"
    )

    with (
        patch(
            "custom_components.speedport.config_flow.aiohttp_client.async_create_clientsession"
        ),
        patch(
            "custom_components.speedport.config_flow.SpeedportClient",
            return_value=mock_client,
        ),
        patch.object(
            flow,
            "async_finish_with_privacy",
            new=AsyncMock(return_value={"type": "create_entry"}),
        ) as finish,
    ):
        res = await flow.async_step_user(
            {CONF_HOST: "https://speedport.ip:8443", CONF_PASSWORD: "secret"}
        )
    assert res == {"type": "create_entry"}
    finish.assert_awaited_once_with(
        title="Speedport Smart 4",
        data={
            CONF_HOST: "speedport.ip:8443",
            CONF_PASSWORD: "secret",
            CONF_USE_HTTPS: True,
        },
    )

    dhcp_res = await flow.async_step_dhcp(SimpleNamespace(ip="192.0.2.5"))
    assert dhcp_res["type"] == "form"
    assert flow._unique_id == "192.0.2.5"

    ssdp_res = await flow.async_step_ssdp(
        SimpleNamespace(ssdp_location="http://192.0.2.6:49000/desc.xml")
    )
    assert ssdp_res["type"] == "form"
    assert flow._unique_id == "192.0.2.6"


@pytest.mark.asyncio
async def test_reconfigure_and_reauth_and_options_flow(hass):
    """Test reconfigure, reauth, and options flows."""
    entry = MagicMock()
    entry.data = {CONF_HOST: "192.0.2.1", CONF_PASSWORD: "old", CONF_USE_HTTPS: False}
    entry.options = {
        CONF_UPDATE_INTERVAL: 60,
        CONF_ENABLE_DEVICE_TRACKER: True,
        CONF_LOGOUT_AFTER_FETCH: False,
    }

    flow = _make_flow(hass)
    flow._get_reconfigure_entry = MagicMock(return_value=entry)
    flow._get_reauth_entry = MagicMock(return_value=entry)

    # Reconfigure initial form
    res = await flow.async_step_reconfigure(None)
    assert res["step_id"] == "reconfigure"

    # Reconfigure auth error, connection error, and success
    mock_client = AsyncMock()
    mock_client.use_https = False
    mock_client.login.side_effect = [
        SpeedportAuthError("bad"),
        SpeedportConnectionError("down"),
        None,
    ]
    with (
        patch(
            "custom_components.speedport.config_flow.aiohttp_client.async_create_clientsession"
        ),
        patch(
            "custom_components.speedport.config_flow.SpeedportClient",
            return_value=mock_client,
        ),
    ):
        r1 = await flow.async_step_reconfigure(
            {CONF_HOST: "https://192.0.2.2:8443", CONF_PASSWORD: "bad"}
        )
        assert r1["errors"] == {"base": "invalid_auth"}
        r2 = await flow.async_step_reconfigure(
            {CONF_HOST: "192.0.2.2/", CONF_PASSWORD: "bad"}
        )
        assert r2["errors"] == {"base": "cannot_connect"}
        r3 = await flow.async_step_reconfigure(
            {CONF_HOST: "192.0.2.2", CONF_PASSWORD: "new"}
        )
        assert r3["type"] == "abort"
        assert r3["data"][CONF_HOST] == "192.0.2.2"
        assert r3["data"][CONF_PASSWORD] == "new"

    # Reauth initial + errors + success
    reauth_form = await flow.async_step_reauth({})
    assert reauth_form["step_id"] == "reauth_confirm"

    mock_client.login.side_effect = [
        SpeedportAuthError("bad"),
        SpeedportConnectionError("down"),
        None,
    ]
    with (
        patch(
            "custom_components.speedport.config_flow.aiohttp_client.async_create_clientsession"
        ),
        patch(
            "custom_components.speedport.config_flow.SpeedportClient",
            return_value=mock_client,
        ),
    ):
        a1 = await flow.async_step_reauth_confirm({CONF_PASSWORD: "bad"})
        assert a1["errors"] == {"base": "invalid_auth"}
        a2 = await flow.async_step_reauth_confirm({CONF_PASSWORD: "bad"})
        assert a2["errors"] == {"base": "cannot_connect"}
        a3 = await flow.async_step_reauth_confirm({CONF_PASSWORD: "fixed"})
        assert a3["type"] == "abort"
        assert a3["data"][CONF_PASSWORD] == "fixed"

    # Options flow
    opt_flow = SpeedportConfigFlow.async_get_options_flow(entry)
    assert isinstance(opt_flow, SpeedportOptionsFlow)
    opt_flow.config_entry = entry  # type: ignore[attr-defined]

    opt_form = await opt_flow.async_step_init(None)
    assert opt_form["step_id"] == "init"

    opt_saved = await opt_flow.async_step_init({CONF_UPDATE_INTERVAL: 120})
    assert opt_saved == {
        "type": "create_entry",
        "title": "",
        "data": {CONF_UPDATE_INTERVAL: 120},
    }
