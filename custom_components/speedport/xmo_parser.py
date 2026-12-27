"""Payload parser helpers for Sagemcom XMO responses."""

from __future__ import annotations

import logging
import re
from typing import Any

from .exceptions import SpeedportConnectionError
from .models import SpeedportData, WlanDevice

_LOGGER = logging.getLogger(__name__)

def _host_value(host: dict[str, Any], key: str, *aliases: str) -> Any:
    """Return the first non-None value from candidate host keys."""
    for candidate in (key, *aliases):
        if candidate in host and host[candidate] is not None:
            return host[candidate]
    return None


def build_sagemcom_data(
    values: dict[str, Any], host_data: dict[str, Any]
) -> SpeedportData:
    """Map XMO status values and host list into SpeedportData."""

    def _text(key: str) -> str:
        value = values.get(key)
        return str(value).strip() if isinstance(value, (str, int, float)) else ""

    def _integer(key: str) -> int | None:
        try:
            return int(values[key])
        except (KeyError, TypeError, ValueError):
            return None

    def _boolean(key: str) -> bool | None:
        value = values.get(key)
        if isinstance(value, bool):
            return value
        if value is None:
            return None
        normalized = str(value).strip().lower()
        if normalized in ("1", "true", "yes", "on", "up", "enabled"):
            return True
        if normalized in ("0", "false", "no", "off", "down", "disabled"):
            return False
        return None

    model_name = _text("model_name")
    if not model_name:
        raise SpeedportConnectionError(
            "XMO login succeeded, but the router returned no model information"
        )

    firmware_version = _text("firmware_version")
    serial_number = _text("serial_number")
    mac_address = _text("mac")
    dsl_downstream_bps = _integer("dsl_downstream")
    dsl_upstream_bps = _integer("dsl_upstream")
    internet_status = _text("internet_status")
    dsl_status = _text("dsl_link_status") or _text("dsl_link_detail")
    wifi_24_enabled = _boolean("wlan_24_enabled")
    wifi_5_enabled = _boolean("wlan_5_enabled")
    guest_24_enabled = _boolean("wlan_guest_24_enabled")
    guest_5_enabled = _boolean("wlan_guest_5_enabled")

    hosts = host_data.get("hosts")
    if isinstance(hosts, dict):
        hosts = [hosts]
    if not isinstance(hosts, list):
        _LOGGER.warning("Speedport XMO API did not return a host list")
        hosts = []

    devices: list[WlanDevice] = []
    wifi_device_counts = {
        "wifi_24_device_count": 0,
        "wifi_5_device_count": 0,
        "wifi_gaming_device_count": 0,
        "wifi_guest_device_count": 0,
    }
    wifi_counts_available = False
    for host in hosts:
        if not isinstance(host, dict):
            continue
        mac = _host_value(
            host,
            "phys_address",
            "physAddress",
            "PhysAddress",
            "macAddress",
            "MACAddress",
            "mac",
            "physicalAddress",
        )
        if not mac:
            continue
        active = _host_value(host, "active", "Active")
        connected = (
            str(active).strip().lower() not in ("0", "false", "off", "down")
            if active is not None
            else True
        )
        interface_type = str(
            _host_value(
                host,
                "interface_type",
                "interfaceType",
                "InterfaceType",
                "detected_device_type",
                "detectedDeviceType",
            )
            or ""
        )
        associated_device = str(
            _host_value(host, "associated_device", "AssociatedDevice") or ""
        )
        layer3_interface = str(
            _host_value(host, "layer3_interface", "Layer3Interface") or ""
        )
        alias_match = re.search(r"Alias=['\"]([^'\"]+)['\"]", associated_device)
        associated_alias = alias_match.group(1).upper() if alias_match else ""
        if connected and interface_type.lower().startswith("wifi"):
            if "GUEST" in layer3_interface.upper() or associated_alias.startswith(
                "GUEST"
            ):
                wifi_counts_available = True
                wifi_device_counts["wifi_guest_device_count"] += 1
            elif associated_alias == "WLAN_2_4":
                wifi_counts_available = True
                wifi_device_counts["wifi_24_device_count"] += 1
            elif associated_alias == "WLAN_5":
                wifi_counts_available = True
                wifi_device_counts["wifi_5_device_count"] += 1
            elif associated_alias == "WLAN_GAMING":
                wifi_counts_available = True
                wifi_device_counts["wifi_gaming_device_count"] += 1
            elif interface_type.lower().startswith("wifi2.4"):
                wifi_counts_available = True
                wifi_device_counts["wifi_24_device_count"] += 1
        devices.append(
            WlanDevice(
                mac=str(mac),
                hostname=str(
                    _host_value(
                        host,
                        "user_host_name",
                        "userHostName",
                        "UserHostName",
                        "host_name",
                        "hostName",
                        "HostName",
                        "DeviceName",
                        "name",
                    )
                    or ""
                ),
                ip=str(_host_value(host, "ip_address", "ipAddress", "IPAddress") or ""),
                type=interface_type,
                connected=connected,
                id=str(_host_value(host, "uid", "id") or mac),
            )
        )

    raw: dict[str, Any] = {
        key: value for key, value in values.items() if value is not None
    }
    raw.update(
        {
            "model_name": model_name,
            "device_type": model_name,
            "device_name": model_name,
            "firmware_version": firmware_version,
            "serial_number": serial_number,
            "mac": mac_address,
            "online_status": internet_status,
            "onlinestatus": internet_status,
            "router_state": internet_status or dsl_status,
            "dsl_link_status": dsl_status,
            "dsl_downstream": dsl_downstream_bps,
            "dsl_upstream": dsl_upstream_bps,
            "wlan_ssid": _text("wlan_ssid"),
            "wlan_5ghz_ssid": _text("wlan_5ghz_ssid"),
            "wlan_guest_ssid": _text("wlan_guest_24_ssid"),
            "dns_v4": _text("dns_v4"),
            "gateway_ip_v4": _text("gateway_ip_v4"),
            "dsl_pop": _text("dsl_pop"),
            "status_datetime": _text("date_time"),
            "router_hostname": _text("device_hostname"),
            "connected_devices_count": sum(device.connected for device in devices),
        }
    )
    if wifi_counts_available:
        raw.update(wifi_device_counts)

    return SpeedportData(
        device_name=model_name,
        firmware_version=firmware_version,
        serial_number=serial_number,
        mac=mac_address,
        online_status=internet_status,
        router_state=internet_status or dsl_status,
        dsl_link_status=dsl_status,
        dsl_downstream=dsl_downstream_bps,
        dsl_upstream=dsl_upstream_bps,
        use_wlan=(
            wifi_24_enabled or wifi_5_enabled
            if wifi_24_enabled is not None or wifi_5_enabled is not None
            else None
        ),
        wlan_ssid=_text("wlan_ssid"),
        wlan_5ghz_ssid=_text("wlan_5ghz_ssid"),
        wlan_guest_active=(
            guest_24_enabled or guest_5_enabled
            if guest_24_enabled is not None or guest_5_enabled is not None
            else None
        ),
        wlan_guest_ssid=_text("wlan_guest_24_ssid"),
        dns_v4=_text("dns_v4"),
        gateway_ip_v4=_text("gateway_ip_v4"),
        use_lte=_boolean("use_lte"),
        devices=devices,
        raw=raw,
    )
