"""Extracted methods (part 1) for SpeedportClient."""

from __future__ import annotations

import logging
import re
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from .models import (
    SpeedportAuthError,
    SpeedportConnectionError,
    SpeedportData,
    WlanDevice,
    _format_mac,
)
from .xmo import XMO_STATUS_PATHS
from .xmo_parser import build_sagemcom_data

_LOGGER = logging.getLogger(__name__)
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


class _SpeedportClientPart1Mixin:
    """Mixin part 1 for SpeedportClient."""

    if TYPE_CHECKING:
        _cached_httokens: dict[str, str]
        _ensure_auth: Any
        _get_json: Any
        _post_json: Any
        _sagemcom_client: Any
        login: Any

    def _build_data(
        self,
        raw: dict[str, Any],
        devices_raw: dict[str, Any],
        totr64_stats: dict[str, Any] | None = None,
    ) -> SpeedportData:
        """Build a SpeedportData object from raw API dictionaries."""
        all_data = {**devices_raw, **raw}
        totr64_stats = totr64_stats or {}

        def _int(val: Any, default: int | None = None) -> int | None:
            try:
                if val is None:
                    return default
                return int(val)
            except (ValueError, TypeError):
                return default

        def _bool(val: Any) -> bool | None:
            if val is None:
                return None
            return str(val).strip().lower() in ("1", "true", "on", "yes", "online")

        # Parse connected devices
        devices: list[WlanDevice] = []
        device_keys = (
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
        for key in device_keys:
            entries = all_data.get(key, [])
            if isinstance(entries, dict):
                entries = [entries]
            elif not isinstance(entries, list):
                continue
            for dev_entry in entries:
                if isinstance(dev_entry, dict) and any(
                    k in dev_entry
                    for k in (
                        "mdevice_mac",
                        "device_mac",
                        "mac_addr",
                        "mac",
                        "mdevice_name",
                        "device_name",
                        "hostname",
                    )
                ):
                    devices.append(WlanDevice.from_dict(dev_entry))

        # Filter out duplicates by MAC
        seen_macs = set()
        unique_devices: list[WlanDevice] = []
        for d in devices:
            if d.mac and d.mac.lower() not in seen_macs:
                seen_macs.add(d.mac.lower())
                unique_devices.append(d)

        _LOGGER.debug("Parsed %d unique connected devices", len(unique_devices))

        # Extract firmware for legacy models (W 724V)
        firmware = str(raw.get("firmware_version", "")).strip()
        if not firmware and "domain_name" in raw:
            parts = str(raw["domain_name"]).split("_")
            if len(parts) >= 3:
                firmware = ".".join(parts[-3:])

        # Final fallback: look for anything that looks like a firmware version in raw keys
        if not firmware:
            for key, value in raw.items():
                if "firmware" in key.lower() and value and isinstance(value, str):
                    firmware = value
                    break

        _LOGGER.debug(
            "Extracted firmware version: %s (raw keys found: %s)",
            firmware,
            list(raw.keys()),
        )

        is_legacy = any(
            x in str(raw.get("domain_name", "")).upper()
            or x in str(raw.get("device_name", "")).upper()
            or x in str(raw.get("model_name", "")).upper()
            for x in ("W_724V", "W 724V")
        )

        dsl_down = _int(raw.get("dsl_downstream", raw.get("dsl_ds_synchro", 0)))
        dsl_up = _int(raw.get("dsl_upstream", raw.get("dsl_us_synchro", 0)))
        inet_down = _int(raw.get("inet_download", 0))
        inet_up = _int(raw.get("inet_upload", 0))

        if not is_legacy:
            # Modern models return bits/s, convert to kbits/s
            if dsl_down is not None:
                dsl_down = dsl_down // 1000
            if dsl_up is not None:
                dsl_up = dsl_up // 1000
            if inet_down is not None:
                inet_down = inet_down // 1000
            if inet_up is not None:
                inet_up = inet_up // 1000

        raw_router_mac = raw.get(
            "mac", raw.get("lan_mac", raw.get("serial_number", ""))
        )
        return SpeedportData(
            device_name=raw.get("device_name", raw.get("model_name", "Speedport")),
            firmware_version=firmware,
            serial_number=raw.get("serial_number", ""),
            mac=_format_mac(raw_router_mac) if raw_router_mac else "",
            online_status=raw.get("onlinestatus", raw.get("online_status", "")),
            router_state=raw.get("router_state", ""),
            # W 724V uses "dsl_link" or "dsl_link_status"
            dsl_link_status=raw.get(
                "dsl_link_status", raw.get("dsl_link", raw.get("status", ""))
            ),
            dsl_downstream=dsl_down,
            dsl_upstream=dsl_up,
            inet_download=inet_down,
            inet_upload=inet_up,
            # W 724V uptime (default to empty string if missing)
            inet_uptime=raw.get("inet_uptime", raw.get("onlinetime", "")),
            dsl_pop=raw.get("dsl_pop", raw.get("dsl_pop_name", "Unknown")),
            use_wlan=_bool(
                raw.get("use_wlan", raw.get("wlan_active", raw.get("wlan_state")))
            ),
            wlan_ssid=raw.get(
                "wlan_ssid",
                raw.get(
                    "ssid_24g", raw.get("ssid", raw.get("wlan_ssid_24g", "Unknown"))
                ),
            ),
            wlan_5ghz_ssid=raw.get(
                "wlan_5ghz_ssid",
                raw.get("ssid_5g", raw.get("wlan_ssid_5g", raw.get("ssid2", ""))),
            ),
            wlan_guest_active=_bool(
                raw.get(
                    "wlan_guest_active",
                    raw.get("use_guest_wlan", raw.get("hsfon_status")),
                )
            ),
            wlan_guest_ssid=raw.get(
                "wlan_guest_ssid",
                raw.get(
                    "ssid_guest",
                    raw.get(
                        "guest_ssid",
                        "Telekom_FON" if raw.get("hsfon_status") == "1" else "Unknown",
                    ),
                ),
            ),
            wlan_office_active=_bool(
                raw.get(
                    "wlan_office_active",
                    raw.get("use_office_wlan", raw.get("wlan_office_state")),
                )
            ),
            wlan_office_ssid=raw.get("wlan_office_ssid", ""),
            public_ip_v4=raw.get(
                "public_ip_v4",
                raw.get(
                    "ip_extern",
                    raw.get(
                        "srv_ipv4_wan",
                        raw.get(
                            "wan_ip4_addr",
                            raw.get(
                                "wan_ip_address",
                                raw.get(
                                    "wan_ipv4",
                                    raw.get(
                                        "onlineipv4",
                                        raw.get(
                                            "other_ip",
                                            raw.get(
                                                "ip_v4",
                                                raw.get(
                                                    "ip",
                                                    totr64_stats.get("totr64_ipv4", ""),
                                                ),
                                            ),
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            public_ip_v6=raw.get(
                "public_ip_v6",
                raw.get(
                    "ip_v6_extern",
                    raw.get(
                        "srv_ipv6_wan",
                        raw.get(
                            "wan_ip6_addr",
                            raw.get(
                                "wan_ipv6",
                                raw.get(
                                    "onlineipv6",
                                    raw.get(
                                        "transmitted_ip_v6_pool_for_lan",
                                        raw.get(
                                            "used_ip_v6_lan",
                                            raw.get(
                                                "other_ip6",
                                                raw.get(
                                                    "ip_v6",
                                                    raw.get(
                                                        "ipv6",
                                                        totr64_stats.get(
                                                            "totr64_ipv6", ""
                                                        ),
                                                    ),
                                                ),
                                            ),
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            dns_v4=raw.get(
                "dns_v4",
                raw.get(
                    "dns_v4_1",
                    raw.get(
                        "dns_server1",
                        raw.get("other_dns", totr64_stats.get("totr64_dns_v4", "")),
                    ),
                ),
            ),
            dns_v6=raw.get("dns_v6", raw.get("dns_v6_1", "")),
            gateway_ip_v4=raw.get("gateway_ip_v4", raw.get("ip_gateway", "")),
            dualstack=_bool(raw.get("dualstack")),
            use_lte=_bool(raw.get("use_lte")),
            dsl_tunnel=_bool(raw.get("dsl_tunnel")),
            lte_tunnel=_bool(raw.get("lte_tunnel")),
            hybrid_tunnel=_bool(raw.get("hybrid_tunnel")),
            ex5g_signal_5g=raw.get("ex5g_signal_5g", ""),
            ex5g_freq_5g=raw.get("ex5g_freq_5g", ""),
            ex5g_signal_lte=raw.get("ex5g_signal_lte", ""),
            ex5g_freq_lte=raw.get("ex5g_freq_lte", ""),
            bytes_received=totr64_stats.get("bytes_received"),
            bytes_sent=totr64_stats.get("bytes_sent"),
            bandwidth_download=totr64_stats.get("bandwidth_download"),
            bandwidth_upload=totr64_stats.get("bandwidth_upload"),
            devices=unique_devices,
            calls=raw.get("calls", []),
            raw=raw,
        )

    async def _post_with_retry(
        self,
        path: str,
        data: dict[str, Any],
        referer: str,
        success_keys: dict[str, str],
    ) -> bool:
        """POST an action, re-login once if session has expired, then check success."""
        await self._ensure_auth()
        result = await self._post_json(path, data, referer=referer, auth=True)
        if not result:
            # Session may have expired between polls — force fresh login and retry once
            _LOGGER.debug("POST %s returned empty, forcing re-login and retry", path)
            self._logged_in = False
            self._cached_httokens.clear()
            await self.login()
            result = await self._post_json(path, data, referer=referer, auth=True)
        return (
            bool(result)
            or result.get("status") == "ok"
            or any(result.get(k) == v for k, v in success_keys.items())
        )

    async def _get_sagemcom_data(self) -> SpeedportData:
        """Fetch the fields displayed by the Pro Plus status page via XMO."""
        if self._sagemcom_client is None:
            raise SpeedportConnectionError("The XMO client is not initialized")

        try:
            values = await self._sagemcom_client.get_values_by_xpaths(
                XMO_STATUS_PATHS,
                ignore_unknown_paths=True,
            )
            host_data = await self._sagemcom_client.get_values_by_xpaths(
                {"hosts": "Device/Hosts/Hosts"},
                options={"capability-flags": {"interface": True}},
                ignore_unknown_paths=True,
            )
        except SpeedportAuthError:
            self._logged_in = False
            raise

        return build_sagemcom_data(values, host_data)

    async def reconnect(self) -> bool:
        """Reconnect the internet connection."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "Internet reconnect is not available for the Speedport XMO API"
            )
        return await self._post_with_retry(
            "data/Connect.json",
            {"req_connect": "reconnect"},
            referer="html/content/internet/con_ipdata.html",
            success_keys={"req_connect": "reconnect"},
        )

    async def reboot(self) -> bool:
        """Reboot the router."""
        if self._sagemcom_client is not None:
            if not self._logged_in:
                await self.login()
            return bool(await self._sagemcom_client.reboot())
        return await self._post_with_retry(
            "data/Reboot.json",
            {"reboot_device": "true"},
            referer="html/content/config/restart.html",
            success_keys={"reboot_device": "true"},
        )

    async def wps_on(self) -> bool:
        """Activate WPS."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "WPS control is not available for the Speedport XMO API"
            )
        return await self._post_with_retry(
            "data/WLANAccess.json",
            {"wlan_add": "on", "wps_key": "connect"},
            referer="html/content/network/wlan_wps.html",
            success_keys={"wlan_add": "on"},
        )

    async def get_update_info(self, check: bool = False) -> dict[str, Any]:
        """Get firmware update information."""
        if self._sagemcom_client is not None:
            return {}
        await self._ensure_auth()
        if check:
            with suppress(Exception):
                await self._post_json(
                    "data/Update.json",
                    {"req_update": "check"},
                    referer="html/content/config/check_for_updates.html",
                )
        # Then get the result
        return await self._get_json(
            "data/Update.json", referer="html/content/config/check_for_updates.html"
        )

    async def install_update(self) -> bool:
        """Trigger firmware update installation."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "Firmware updates are not available through the Speedport XMO API"
            )
        await self._ensure_auth()
        result = await self._post_json(
            "data/Update.json",
            {"req_update": "start"},
            referer="html/content/config/check_for_updates.html",
        )
        return result.get("status") == "ok"
