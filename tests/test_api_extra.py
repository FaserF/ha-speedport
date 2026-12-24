"""Extra unit tests for Speedport API client and Sagemcom XMO edge cases."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.speedport.api import (
    SpeedportAuthError,
    SpeedportClient,
    SpeedportConnectionError,
    _decode,
    _parse_response,
    _simplify_response,
)
from custom_components.speedport.xmo import SagemcomXmoClient, build_sagemcom_data


def _resp_ctx(text="", status=200, url="http://192.0.2.1/"):
    resp = MagicMock()
    resp.status = status
    resp.url = url
    resp.text = AsyncMock(return_value=text)
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=None)
    return resp


def test_simplify_decode_and_parse_edge_cases():
    """Test _simplify_response, _decode, and _parse_response fallback paths."""
    nested = [
        "not_a_dict",
        {
            "varid": "outer",
            "varvalue": [
                {"varid": "k1", "varvalue": [{"varid": "inner", "varvalue": "v1"}]},
            ],
        },
        {
            "varid": "outer",
            "varvalue": [{"varid": "k1", "varvalue": "v2"}],
        },
        {
            "varid": "mixed",
            "varvalue": [{"varid": "sub", "varvalue": "val"}, "plain_item"],
        },
    ]
    res = _simplify_response(nested)
    assert res["outer"] == [{"k1": {"inner": "v1"}}, {"k1": "v2"}]
    assert res["mixed"] == [{"sub": "val"}, "plain_item"]

    # Invalid hex decode returns input string
    assert _decode("not_hex") == "not_hex"
    # Valid hex that isn't valid ciphertext returns input
    assert _parse_response("aa" * 30, key="00" * 32, fallback_key="11" * 32) == {}
    # Invalid JSON returns {}
    assert _parse_response("{bad json") == {}


@pytest.mark.asyncio
async def test_client_sagemcom_actions_and_xmo_detection():
    """Test XMO detection, Sagemcom action errors, reboot, and logout."""
    session = MagicMock()
    session.cookie_jar = MagicMock()
    session.get = MagicMock(
        return_value=_resp_ctx(
            'GUI_ACTIVATE_SHA512ENCODE_OPT: 1, GUI_PASSWORD_SALT: "", XMO_REMOTE_HOST: ""'
        )
    )
    client = SpeedportClient("https://192.0.2.1", "secret", session)
    assert client.use_https is True
    assert await client._uses_sagemcom_xmo() is True

    # Non-200 XMO detection
    client._xmo_api_detected = None
    session.get = MagicMock(return_value=_resp_ctx("nope", status=404))
    assert await client._uses_sagemcom_xmo() is False

    # Sagemcom actions
    client._xmo_api_detected = True
    client._sagemcom_client = MagicMock()
    client._sagemcom_client.reboot = AsyncMock(return_value=True)
    client._sagemcom_client.login = AsyncMock()
    client._sagemcom_client.logout = AsyncMock(side_effect=RuntimeError("boom"))
    client._logged_in = False

    assert await client.reboot() is True
    client._sagemcom_client.login.assert_awaited_once()
    assert await client.get_update_info() == {}

    with pytest.raises(SpeedportConnectionError):
        await client.reconnect()
    with pytest.raises(SpeedportConnectionError):
        await client.wps_on()
    with pytest.raises(SpeedportConnectionError):
        await client.install_update()
    with pytest.raises(SpeedportConnectionError):
        await client.set_wifi_guest(True)
    with pytest.raises(SpeedportConnectionError):
        await client.set_wifi_office(True)
    with pytest.raises(SpeedportConnectionError):
        await client.set_wifi(True)

    client._logged_in = True
    await client.logout()
    assert client.is_logged_in is False


@pytest.mark.asyncio
async def test_client_totr64_and_wifi_update_retries():
    """Test ToTR64 SOAP fault 9801, ClientConnectorError, IPv4/IPv6/DNS parsing, and retries."""
    session = MagicMock()
    session.cookie_jar = MagicMock()
    client = SpeedportClient("192.0.2.1", "pw", session)

    soap_ok = (
        "<Name>BytesReceived</Name><Value>1000</Value>"
        "<Name>BytesSent</Name><Value>500</Value>"
        "<Name>IPv4Address.1.IPAddress</Name><Value>9.8.7.6</Value>"
        "<Name>IPv6Address.1.IPAddress</Name><Value>2001:db8::2</Value>"
        "<Name>DNSServer</Name><Value>1.1.1.1, 8.8.8.8</Value>"
    )
    session.post = MagicMock(return_value=_resp_ctx(soap_ok))
    stats = await client._get_totr64_stats()
    assert stats["totr64_ipv4"] == "9.8.7.6"
    assert stats["totr64_ipv6"] == "2001:db8::2"
    assert stats["totr64_dns_v4"] == "1.1.1.1"

    # Fault 9801 sets backoff
    session.post = MagicMock(return_value=_resp_ctx("<fault>9801</fault>"))
    assert await client._get_totr64_stats() == {}
    assert await client._get_totr64_stats() == {}  # hits backoff early return

    # ClientConnectorError disables ToTR64
    client._totr64_backoff_until = 0.0
    session.post = MagicMock(
        side_effect=aiohttp.ClientConnectorError(MagicMock(), OSError("refused"))
    )
    assert await client._get_totr64_stats() == {}
    assert client._totr64_enabled is False

    # Generic ClientError backs off
    client._totr64_enabled = True
    session.post = MagicMock(side_effect=aiohttp.ClientError("timeout"))
    assert await client._get_totr64_stats() == {}

    # Update info and install_update
    client._logged_in = True
    with (
        patch.object(
            client, "_post_json", new=AsyncMock(return_value={"status": "ok"})
        ) as post_j,
        patch.object(
            client, "_get_json", new=AsyncMock(return_value={"status": "up_to_date"})
        ),
    ):
        assert await client.get_update_info(check=True) == {"status": "up_to_date"}
        assert await client.install_update() is True
        assert post_j.await_count == 2

    # _post_with_retry re-login on empty response
    with (
        patch.object(
            client, "_post_json", new=AsyncMock(side_effect=[{}, {"status": "ok"}])
        ),
        patch.object(client, "login", new=AsyncMock()) as mock_login,
    ):
        assert await client.reconnect() is True
        mock_login.assert_awaited_once()

    # set_wifi_guest & set_wifi_office fallback to _set_module_state
    client._logged_in = True
    with (
        patch.object(client, "_post_json", new=AsyncMock(return_value={})),
        patch.object(
            client, "_set_module_state", new=AsyncMock(return_value=True)
        ) as set_mod,
    ):
        assert await client.set_wifi_guest(True) is True
        assert await client.set_wifi_office(False) is True
        assert set_mod.await_count == 2


@pytest.mark.asyncio
async def test_xmo_client_errors_logout_reboot_and_build_data():
    """Test SagemcomXmoClient error translations, logout, reboot, and build_sagemcom_data."""
    session = MagicMock()
    xmo = SagemcomXmoClient("router.example", "pw", session)

    for desc, exc_cls in [
        ("XMO_AUTHENTICATION_ERR", SpeedportAuthError),
        ("XMO_INVALID_SESSION_ERR", SpeedportAuthError),
        ("XMO_LOGIN_RETRY_ERR", SpeedportConnectionError),
        ("XMO_ACCESS_RESTRICTION_ERR", SpeedportConnectionError),
        ("XMO_SOME_OTHER_ERR", SpeedportConnectionError),
    ]:
        with pytest.raises(exc_cls):
            xmo._raise_xmo_error(desc)

    with pytest.raises(SpeedportConnectionError):
        xmo._check_response({})
    with pytest.raises(SpeedportConnectionError):
        xmo._check_response(
            {
                "reply": {
                    "error": {"description": "XMO_REQUEST_ACTION_ERR"},
                    "actions": "bad",
                }
            }
        )

    # Logout when not logged in is a no-op; when logged in calls _request
    await xmo.logout()
    xmo._session_id = 5
    session.post = MagicMock(
        return_value=_resp_ctx(
            json.dumps(
                {
                    "reply": {
                        "error": {"description": "XMO_REQUEST_NO_ERR"},
                        "actions": [],
                    }
                }
            )
        )
    )
    assert await xmo.reboot() is True
    await xmo.logout()
    assert xmo._session_id == 0

    # Invalid JSON / HTTP error in _request
    session.post = MagicMock(return_value=_resp_ctx("not-json", status=500))
    with pytest.raises(SpeedportConnectionError):
        await xmo._request([])

    # build_sagemcom_data missing model raises; single dict host works
    with pytest.raises(SpeedportConnectionError):
        build_sagemcom_data({}, {})
    built = build_sagemcom_data(
        {
            "model_name": "Speedport Pro Plus",
            "wlan_24_enabled": "1",
            "wlan_5_enabled": "0",
        },
        {"hosts": {"PhysAddress": "02:00:00:00:00:01", "Active": "1"}},
    )
    assert built.device_name == "Speedport Pro Plus"
    assert built.use_wlan is True
    assert len(built.devices) == 1
