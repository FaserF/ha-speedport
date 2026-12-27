"""Device tracker platform for Telekom Speedport integration."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from homeassistant.components.device_tracker import ScannerEntity, SourceType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import WlanDevice
from .const import CONF_ENABLE_DEVICE_TRACKER, DATA_COORDINATOR, DOMAIN
from .coordinator import SpeedportDataCoordinator
from .device_identity import RouterPeerBridge, normalize_mac

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    enable_tracker = entry.options.get(
        CONF_ENABLE_DEVICE_TRACKER,
        entry.data.get(CONF_ENABLE_DEVICE_TRACKER, True),
    )
    if not enable_tracker:
        _LOGGER.debug("Device tracker disabled in entry options for %s", entry.title)
        return

    coordinator: SpeedportDataCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]

    tracked: set[str] = set()

    _LOGGER.debug(
        "Setting up Speedport device tracker for %s (devices in coordinator: %d)",
        entry.title,
        len(coordinator.data.devices) if coordinator.data else 0,
    )

    @callback
    def _add_new_devices() -> None:
        """Add any new devices from the latest coordinator data."""
        if coordinator.data is None:
            _LOGGER.debug("Coordinator data is None, no device trackers added yet")
            return
        new_entities = []
        peer_hostnames: dict[str, str] = {}
        for device in coordinator.data.devices:
            mac = normalize_mac(device.mac) or device.mac.lower()
            if mac and device.hostname:
                peer_hostnames[mac] = device.hostname
            if not mac or mac in tracked:
                continue
            # Yield duplicate LAN device_tracker creation when a primary router
            # peer (e.g. OpenWrt) already owns this normalized MAC.
            if RouterPeerBridge.is_mac_owned_by_primary(
                hass, mac, exclude_domain=DOMAIN
            ):
                _LOGGER.debug(
                    "Skipping duplicate Speedport tracker for %s (%s) — owned by primary LAN peer",
                    device.hostname or "unknown",
                    mac,
                )
                continue
            tracked.add(mac)
            _LOGGER.debug(
                "Adding device tracker for %s (%s)",
                device.hostname or "unknown",
                mac,
            )
            new_entities.append(SpeedportDeviceTracker(coordinator, mac))
        RouterPeerBridge.publish(
            hass,
            domain=DOMAIN,
            entry_id=entry.entry_id,
            role="wan_peer",
            macs=set(peer_hostnames.keys()),
            hostnames=peer_hostnames,
        )
        if new_entities:
            _LOGGER.debug("Adding %d new device tracker entities", len(new_entities))
            async_add_entities(new_entities)
        else:
            _LOGGER.debug(
                "No new device tracker entities to add (total tracked: %d, coordinator devices: %d)",
                len(tracked),
                len(coordinator.data.devices),
            )

    # Register callback to add new devices on each update
    entry.async_on_unload(coordinator.async_add_listener(_add_new_devices))
    entry.async_on_unload(
        lambda: RouterPeerBridge.unregister(hass, DOMAIN, entry.entry_id)
    )

    # Add devices from initial data
    _add_new_devices()


class SpeedportDeviceTracker(
    CoordinatorEntity[SpeedportDataCoordinator], ScannerEntity
):
    """Speedport device tracker entity."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Return if the entity should be enabled when first added."""
        return True

    def __init__(self, coordinator: SpeedportDataCoordinator, mac: str) -> None:
        """Initialize the device tracker."""
        super().__init__(coordinator)
        self.coordinator = coordinator
        self._mac = mac.lower()
        config_entry = coordinator.config_entry
        assert config_entry is not None
        self._attr_unique_id = f"{config_entry.entry_id}_tracker_{self._mac}"

    def _get_device(self) -> WlanDevice | None:
        """Get the tracked device from coordinator data."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get_device(self._mac)

    @property
    def is_connected(self) -> bool:
        """Return True if the device is currently connected."""
        device = self._get_device()
        if device is None:
            return False
        return device.connected

    @property
    def source_type(self) -> SourceType:
        """Return the source type."""
        return SourceType.ROUTER

    @property  # type: ignore[misc]
    def device_info(self) -> DeviceInfo:
        """Return device info with the tracked device MAC connection."""
        short_hash = hashlib.sha256(self._mac.encode("utf-8")).hexdigest()[:6]
        return DeviceInfo(
            connections={(dr.CONNECTION_NETWORK_MAC, dr.format_mac(self._mac))},
            name=self.hostname or f"Speedport Client {short_hash}",
        )

    @property
    def ip_address(self) -> str | None:
        """Return the IP address of the device."""
        device = self._get_device()
        return device.ip if device else None

    @property
    def mac_address(self) -> str | None:
        """Return the MAC address of the device."""
        return self._mac

    @property
    def hostname(self) -> str | None:
        """Return the hostname of the device."""
        device = self._get_device()
        return device.hostname if device else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra attributes."""
        device = self._get_device()
        if device is None:
            return {}
        return {
            "connection_type": device.type,
            "speed": device.speed,
            "rssi": device.rssi,
            "downspeed": device.downspeed,
            "upspeed": device.upspeed,
            "ipv6": device.ipv6,
            "gua_ipv6": device.gua_ipv6,
            "ula_ipv6": device.ula_ipv6,
            "fixed_dhcp": device.fix_dhcp,
            "hasui": device.hasui,
            "reservedip": device.reservedip,
            "slave": device.slave,
            "use_dhcp": device.use_dhcp,
            "wifi": device.wifi,
            "id": device.id,
        }
