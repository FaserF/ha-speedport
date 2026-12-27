"""Extracted methods (part 3) for SpeedportClient."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING, Any

from .models import (
    SpeedportAuthError,
    SpeedportConnectionError,
    SpeedportData,
)

_LOGGER = logging.getLogger(__name__)
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


class _SpeedportClientPart3Mixin:
    """Mixin part 3 for SpeedportClient."""

    if TYPE_CHECKING:
        _build_data: Any
        _get_json: Any
        _get_sagemcom_data: Any
        _get_totr64_stats: Any
        _logged_in: bool
        _sagemcom_client: Any
        _uses_sagemcom_xmo: Any
        login: Any

    async def _ensure_auth(self) -> None:
        """Ensure we are logged in."""
        if not self._logged_in:
            await self.login()

    async def get_all_data(self) -> SpeedportData:
        """Fetch all available data from the router."""
        if await self._uses_sagemcom_xmo():
            if not self._logged_in or self._sagemcom_client is None:
                await self.login()
            return await self._get_sagemcom_data()

        raw: dict[str, Any] = {}

        # 1. ToTR64 / CWMP Traffic & Bandwidth stats (Port 5438)
        # MUST be fetched BEFORE creating an authenticated Web UI session.
        # The Smart 4R CWMP server returns SOAP fault 9801 ("Session active")
        # if an active HTTP Web UI session is currently open.
        totr64_stats = await self._get_totr64_stats()

        # 2. Public Status — always available, even without auth on W 724V.
        # This gives us domain_name (e.g. "Speedport_W_724V_...") for model detection.
        try:
            status = await self._get_json("data/Status.json")
            raw.update(status)
        except Exception as err:
            _LOGGER.debug("Optional Status.json fetch failed: %s", err)

        # Detect legacy W 724V early using domain_name from Status.json
        # (device_name may not yet be populated at this stage)
        domain_name = str(raw.get("domain_name", ""))
        device_name = str(raw.get("device_name", ""))
        model_name = str(raw.get("model_name", ""))
        is_legacy_w724v = any(
            x in domain_name or x in device_name or x in model_name
            for x in ("W_724V", "W 724V")
        )
        __LOGGER.debug(
            "Model detection: domain_name=%s, device_name=%s, model_name=%s, is_legacy_w724v=%s",
            domain_name,
            device_name,
            model_name,
            is_legacy_w724v,
        )

        # Auth required for the rest
        await self._ensure_auth()

        if is_legacy_w724v:
            # For W 724V: fetch Status.json again after auth (session cookie may unlock more fields)
            __LOGGER.debug("Legacy W 724V detected — fetching authenticated Status.json")
            try:
                status_auth = await self._get_json(
                    "data/Status.json", referer="html/login/index.html"
                )
                raw.update(status_auth)
            except Exception as exc:
                __LOGGER.debug("Status.json auth fetch failed (W 724V): %s", exc)

            # W 724V fallback endpoints for WLAN and DSL details concurrently
            legacy_eps = [
                ("data/WLAN.json", "html/content/network/wlan_basic.html"),
                ("data/WLANBasic.json", "html/content/network/wlan_basic.html"),
                (
                    "data/WLANSettings.json",
                    "html/content/network/wlan_settings.html",
                ),
                ("data/WLANGuest.json", "html/content/network/wlan_guest.html"),
                ("data/LAN.json", "html/content/network/lan.html"),
                ("data/IPData.json", "html/content/internet/con_ipdata.html"),
                ("data/Internet.json", "html/content/internet/con_ipdata.html"),
                ("data/PhoneCalls.json", "html/content/phone/phone_list.html"),
            ]
            legacy_results = await asyncio.gather(
                *(self._get_json(ep, referer=ref) for ep, ref in legacy_eps),
                return_exceptions=True,
            )
            for res in legacy_results:
                if isinstance(res, dict):
                    raw.update(res)

            # Overview last (may return partial data on W 724V — don't override good values)
            try:
                overview = await self._get_json(
                    "data/Overview.json",
                    referer="html/content/overview/index.html",
                )
                for k, v in overview.items():
                    if k not in raw or not raw[k]:
                        raw[k] = v
            except (SpeedportConnectionError, SpeedportAuthError, TimeoutError):
                raise
            except Exception as exc:
                __LOGGER.debug("Overview.json fetch failed (W 724V): %s", exc)

        else:
            # Modern models (Smart 3, Smart 4, Smart 4R, Pro):
            # The router web server handles only ONE authenticated request at a time
            # with the same session token — parallel requests all return "Session expired".
            # We fetch endpoints sequentially; the small latency cost (~200 ms) is
            # far outweighed by eliminating the session conflicts that lock out the
            # Telekom Zuhause / MeinMagenta apps.
            for path, referer, auth in (
                ("data/Overview.json", "html/content/overview/index.html", False),
                (
                    "data/SecureStatus.json",
                    "html/content/overview/index.html",
                    True,
                ),
                (
                    "data/WLANBasic.json",
                    "html/content/network/wlan_basic.html",
                    False,
                ),
                (
                    "data/WLANSettings.json",
                    "html/content/network/wlan_settings.html",
                    False,
                ),
                ("data/LAN.json", "html/content/network/lan.html", False),
                # IPData.json: modern routers (Smart 4 Typ A/B) may encrypt with DEFAULT_KEY
                # or session _login_key depending on firmware. We try auth=False first.
                (
                    "data/IPData.json",
                    "html/content/internet/con_ipdata.html",
                    False,
                ),
                (
                    "data/IPData.json",
                    "html/content/internet/con_ipdata.html",
                    True,
                ),
                # data/Internet.json is an alternative endpoint used on some firmwares
                (
                    "data/Internet.json",
                    "html/content/internet/con_ipdata.html",
                    False,
                ),
                (
                    "data/Internet.json",
                    "html/content/internet/con_ipdata.html",
                    True,
                ),
                (
                    "data/PhoneCalls.json",
                    "html/content/phone/phone_list.html",
                    True,
                ),
            ):
                try:
                    result = await self._get_json(path, referer=referer, auth=auth)
                    if result:
                        raw.update(result)
                except (SpeedportConnectionError, SpeedportAuthError, TimeoutError):
                    raise
                except Exception as exc:
                    __LOGGER.debug("Failed to fetch %s: %s", path, exc)

            # IPData fallback: if we still didn't get any public IP field, try
            # SecureStatus with auth=True as last resort — some firmwares include
            # IP addresses there.
            _ip_fields = (
                "public_ip_v4",
                "ip_extern",
                "srv_ipv4_wan",
                "wan_ip4_addr",
                "wan_ip_address",
                "wan_ipv4",
                "onlineipv4",
                "other_ip",
                "ip_v4",
            )
            # If session was invalidated during the fetch of protected endpoints,
            # raise SpeedportAuthError so the coordinator performs a clean re-login and refetches.
            if not self._logged_in:
                __LOGGER.debug(
                    "Session expired during data fetch, raising SpeedportAuthError for retry"
                )
                raise SpeedportAuthError("Session expired during poll")

        # Heartbeat: Login.json GET fills missing fields regardless of model
        try:
            heartbeat = await self._get_json(
                "data/Login.json",
                referer="html/content/overview/index.html",
            )
            for k, v in heartbeat.items():
                if k not in raw or not raw[k]:
                    raw[k] = v
        except (SpeedportConnectionError, SpeedportAuthError, TimeoutError):
            raise
        except Exception as exc:
            __LOGGER.debug("Login.json heartbeat failed: %s", exc)

        __LOGGER.debug("Merged raw keys: %s", list(raw.keys()))

        # Devices — fetch sequentially with appropriate referers to avoid session conflicts.
        # Speedport Smart 4 Typ A and modern firmware return DeviceList.json without referer/token.
        devices_raw: dict[str, Any] = {}
        for device_path, referer, auth in (
            ("data/DeviceList.json", "", False),
            ("data/DeviceList.json", "html/content/network/devices.html", False),
            ("data/DeviceList.json", "", True),
            ("data/DeviceList.json", "html/content/network/devices.html", True),
            ("data/HomeNetwork.json", "", False),
            ("data/HomeNetwork.json", "html/content/network/homenetwork.html", False),
            ("data/HomeNetwork.json", "html/content/network/homenetwork.html", True),
            ("data/LAN.json", "", False),
            ("data/LAN.json", "html/content/network/lan.html", False),
            ("data/Modules.json", "html/content/overview/index.html", False),
        ):
            try:
                d_raw = await self._get_json(device_path, referer=referer, auth=auth)
                if isinstance(d_raw, dict) and d_raw:
                    devices_raw.update(d_raw)
                    # Stop querying fallback endpoints if we already found actual per-device entries
                    if any(
                        k in d_raw and d_raw[k]
                        for k in (
                            "addmwlandevice",
                            "addmwlandevice_5g",
                            "addmwlan5device",
                            "addmlandevice",
                            "addmdevice",
                            "wlandevice",
                            "landevice",
                            "device",
                            "mdevice",
                            "homenetwork",
                            "lan1_device",
                            "lan2_device",
                            "lan3_device",
                            "lan4_device",
                        )
                    ):
                        break
            except (SpeedportConnectionError, SpeedportAuthError, TimeoutError):
                raise
            except Exception as exc:
                __LOGGER.debug("Failed to fetch %s: %s", device_path, exc)

        if not raw and not devices_raw:
            raise SpeedportConnectionError("No data returned from Speedport router")

        return self._build_data(raw, devices_raw, totr64_stats=totr64_stats)
