"""Sensor platform for Telekom Speedport integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfDataRate,
    UnitOfInformation,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import DATA_COORDINATOR, DOMAIN
from .coordinator import SpeedportDataCoordinator
from .entity import SpeedportEntity

# Timestamps from the router are local German time. Resolved at import, which
# Home Assistant runs in an executor, so the event loop never reads tzdata.
ROUTER_TIME_ZONE = ZoneInfo("Europe/Berlin")

# The router reports 0 dBm for a radio link that is not connected; a real
# signal strength is always negative.
SIGNAL_STRENGTH_KEYS = ("ex5g_signal_5g", "ex5g_signal_lte")


@dataclass(frozen=True, kw_only=True)
class SpeedportSensorEntityDescription(SensorEntityDescription):
    """Description for Speedport sensors."""

    data_key: str = ""


SENSORS: tuple[SpeedportSensorEntityDescription, ...] = (
    SpeedportSensorEntityDescription(
        key="router_state",
        translation_key="router_state",
        name="Router State",
        icon="mdi:router-wireless",
        data_key="router_state",
    ),
    SpeedportSensorEntityDescription(
        key="online_status",
        translation_key="online_status",
        name="Online Status",
        icon="mdi:web",
        data_key="onlinestatus",
    ),
    SpeedportSensorEntityDescription(
        key="public_ip_v4",
        translation_key="public_ip_v4",
        name="Public IPv4",
        icon="mdi:earth",
        data_key="public_ip_v4",
    ),
    SpeedportSensorEntityDescription(
        key="public_ip_v6",
        translation_key="public_ip_v6",
        name="Public IPv6",
        icon="mdi:earth",
        data_key="public_ip_v6",
    ),
    SpeedportSensorEntityDescription(
        key="dsl_downstream",
        translation_key="dsl_downstream",
        name="DSL Downstream Speed",
        icon="mdi:download",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBITS_PER_SECOND,
        data_key="dsl_downstream",
    ),
    SpeedportSensorEntityDescription(
        key="dsl_upstream",
        translation_key="dsl_upstream",
        name="DSL Upstream Speed",
        icon="mdi:upload",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBITS_PER_SECOND,
        data_key="dsl_upstream",
    ),
    SpeedportSensorEntityDescription(
        key="inet_download",
        translation_key="inet_download",
        name="Internet Download",
        icon="mdi:download-network",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBITS_PER_SECOND,
        data_key="inet_download",
    ),
    SpeedportSensorEntityDescription(
        key="inet_upload",
        translation_key="inet_upload",
        name="Internet Upload",
        icon="mdi:upload-network",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.KILOBITS_PER_SECOND,
        data_key="inet_upload",
    ),
    SpeedportSensorEntityDescription(
        key="wlan_ssid",
        translation_key="wlan_ssid",
        name="WLAN SSID (2.4 GHz)",
        icon="mdi:wifi",
        data_key="wlan_ssid",
    ),
    SpeedportSensorEntityDescription(
        key="wlan_5ghz_ssid",
        translation_key="wlan_5ghz_ssid",
        name="WLAN SSID (5 GHz)",
        icon="mdi:wifi",
        data_key="wlan_5ghz_ssid",
    ),
    SpeedportSensorEntityDescription(
        key="dns_v4",
        translation_key="dns_v4",
        name="DNS Server (IPv4)",
        icon="mdi:dns",
        data_key="dns_v4",
    ),
    SpeedportSensorEntityDescription(
        key="connected_devices_count",
        translation_key="connected_devices_count",
        name="Connected Devices",
        icon="mdi:devices",
        state_class=SensorStateClass.MEASUREMENT,
        data_key="_connected_devices_count",
    ),
    SpeedportSensorEntityDescription(
        key="dsl_link_status",
        translation_key="dsl_link_status",
        name="DSL Link Status",
        icon="mdi:router-network",
        data_key="dsl_link_status",
    ),
    SpeedportSensorEntityDescription(
        key="inet_uptime",
        translation_key="inet_uptime",
        name="Internet Uptime",
        device_class=SensorDeviceClass.TIMESTAMP,
        data_key="inet_uptime",
    ),
    SpeedportSensorEntityDescription(
        key="dsl_pop",
        translation_key="dsl_pop",
        name="DSL Access Point (PoP)",
        icon="mdi:map-marker-radius",
        data_key="dsl_pop",
    ),
    SpeedportSensorEntityDescription(
        key="ex5g_signal_5g",
        translation_key="ex5g_signal_5g",
        name="5G Signal Strength",
        icon="mdi:signal",
        native_unit_of_measurement="dBm",
        state_class=SensorStateClass.MEASUREMENT,
        data_key="ex5g_signal_5g",
    ),
    SpeedportSensorEntityDescription(
        key="ex5g_freq_5g",
        translation_key="ex5g_freq_5g",
        name="5G Frequency",
        icon="mdi:signal-5g",
        data_key="ex5g_freq_5g",
    ),
    SpeedportSensorEntityDescription(
        key="ex5g_signal_lte",
        translation_key="ex5g_signal_lte",
        name="LTE Signal Strength",
        icon="mdi:signal",
        native_unit_of_measurement="dBm",
        state_class=SensorStateClass.MEASUREMENT,
        data_key="ex5g_signal_lte",
    ),
    SpeedportSensorEntityDescription(
        key="ex5g_freq_lte",
        translation_key="ex5g_freq_lte",
        name="LTE Frequency",
        icon="mdi:signal-4g",
        data_key="ex5g_freq_lte",
    ),
    SpeedportSensorEntityDescription(
        key="calls",
        translation_key="calls",
        name="Call List",
        icon="mdi:phone-log",
        data_key="calls",
    ),
    SpeedportSensorEntityDescription(
        key="bytes_received",
        translation_key="bytes_received",
        name="Total Data Received",
        icon="mdi:download-network-outline",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        data_key="bytes_received",
    ),
    SpeedportSensorEntityDescription(
        key="bytes_sent",
        translation_key="bytes_sent",
        name="Total Data Sent",
        icon="mdi:upload-network-outline",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        data_key="bytes_sent",
    ),
    SpeedportSensorEntityDescription(
        key="bandwidth_download",
        translation_key="bandwidth_download",
        name="Download Bandwidth",
        icon="mdi:download-network",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        data_key="bandwidth_download",
    ),
    SpeedportSensorEntityDescription(
        key="bandwidth_upload",
        translation_key="bandwidth_upload",
        name="Upload Bandwidth",
        icon="mdi:upload-network",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        data_key="bandwidth_upload",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Speedport sensors."""
    coordinator: SpeedportDataCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]

    entities = []
    for description in SENSORS:
        # Filter out LTE/5G sensors if the router definitely doesn't support them
        if (
            description.key.startswith("ex5g_") or description.key.startswith("lte_")
        ) and (coordinator.data and coordinator.data.use_lte is False):
            continue
        entities.append(SpeedportSensor(coordinator, description))

    async_add_entities(entities)

    tracked_mesh_nodes: set[str] = set()

    @callback
    def _add_new_mesh_nodes() -> None:
        """Add any new mesh nodes from the latest coordinator data."""
        if coordinator.data is None:
            return

        new_entities = []
        for device in coordinator.data.devices:
            if device.type == "2" or device.slave == "1":
                mac = device.mac.lower()
                if mac and mac not in tracked_mesh_nodes:
                    tracked_mesh_nodes.add(mac)
                    new_entities.extend(
                        [
                            SpeedportMeshNodeSensor(coordinator, mac, "downspeed"),
                            SpeedportMeshNodeSensor(coordinator, mac, "upspeed"),
                        ]
                    )

        if new_entities:
            async_add_entities(new_entities)

    entry.async_on_unload(coordinator.async_add_listener(_add_new_mesh_nodes))
    _add_new_mesh_nodes()


class SpeedportSensor(SpeedportEntity, SensorEntity):
    """Speedport sensor entity."""

    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"calls", "phone_number", "devices"})
    entity_description: SpeedportSensorEntityDescription

    def __init__(
        self,
        coordinator: SpeedportDataCoordinator,
        description: SpeedportSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{description.key}"

        # Disable rarely used sensors by default
        if description.key in (
            "dns_v4",
            "dsl_pop",
            "ex5g_signal_5g",
            "ex5g_freq_5g",
            "ex5g_signal_lte",
            "ex5g_freq_lte",
        ) or description.key.startswith("ex5g_"):
            self._attr_entity_registry_enabled_default = False

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def native_value(self) -> StateType | datetime:
        """Return the sensor value."""
        data = self.coordinator.data
        if data is None:
            return None

        key = self.entity_description.data_key

        # Special computed key
        if key == "_connected_devices_count":
            return len(data.devices)

        if key == "calls":
            return len(data.calls)

        # Try direct attribute first
        val = getattr(data, key, None)
        if val is None:
            # Fall back to raw dict
            val = data.raw.get(key)

        if val == "":
            return None

        if key in SIGNAL_STRENGTH_KEYS:
            try:
                return None if val is None or float(val) == 0 else val
            except (TypeError, ValueError):
                return None

        # For numeric data rate sensors, try to return int
        if self.entity_description.native_unit_of_measurement in (
            UnitOfDataRate.KILOBITS_PER_SECOND,
            UnitOfDataRate.BITS_PER_SECOND,
        ):
            try:
                return int(val) if val is not None else None
            except (TypeError, ValueError):
                return None

        # Handle timestamp sensors
        if self.entity_description.device_class == SensorDeviceClass.TIMESTAMP and val:
            try:
                # Format is usually YYYY-MM-DD HH:MM:SS
                date = datetime.strptime(str(val), "%Y-%m-%d %H:%M:%S").replace(
                    second=0
                )
                return date.replace(tzinfo=ROUTER_TIME_ZONE)
            except (ValueError, TypeError):
                return None

        return val

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra attributes."""
        if self.coordinator.data is None:
            return {}
        data = self.coordinator.data
        if self.entity_description.key == "router_state":
            return {
                "mac": data.mac,
                "device_name": data.device_name,
                "model_name": data.raw.get("model_name") or data.raw.get("device_type"),
            }
        if self.entity_description.key == "connected_devices_count":
            return {
                "devices": [
                    {
                        "name": d.hostname or "Unknown",
                        "ip": d.ip,
                        "mac": d.mac,
                        "type": d.type,
                    }
                    for d in data.devices
                    if d.connected
                ]
            }
        if self.entity_description.key == "calls":
            return {
                "calls": [
                    {
                        k: v
                        for k, v in call.items()
                        if k
                        not in (
                            "number",
                            "phone_number",
                            "remote_number",
                            "caller",
                            "called",
                            "dialed",
                            "name",
                        )
                    }
                    for call in data.calls
                    if isinstance(call, dict)
                ]
            }
        return {}


class SpeedportMeshNodeSensor(SpeedportEntity, SensorEntity):
    """Speedport mesh node sensor entity."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_registry_enabled_default = True

    def __init__(
        self,
        coordinator: SpeedportDataCoordinator,
        mac: str,
        sensor_type: str,
    ) -> None:
        """Initialize the mesh node sensor."""
        super().__init__(coordinator)
        self.coordinator = coordinator
        self._mac = mac.lower()
        self._sensor_type = sensor_type
        config_entry = coordinator.config_entry
        assert config_entry is not None

        device = self._get_device()
        hostname = device.hostname if device and device.hostname else self._mac

        self._attr_unique_id = f"{config_entry.entry_id}_{self._mac}_{sensor_type}"

        if sensor_type == "downspeed":
            self._attr_translation_key = "mesh_downspeed"
            self._attr_name = f"{hostname} Download Speed"
            self._attr_icon = "mdi:download-network"
            self._attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
            self._attr_device_class = SensorDeviceClass.DATA_RATE
        else:
            self._attr_translation_key = "mesh_upspeed"
            self._attr_name = f"{hostname} Upload Speed"
            self._attr_icon = "mdi:upload-network"
            self._attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
            self._attr_device_class = SensorDeviceClass.DATA_RATE

    def _get_device(self) -> Any:
        """Get the tracked device from coordinator data."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get_device(self._mac)

    @property
    def native_value(self) -> StateType:
        """Return the sensor value."""
        device = self._get_device()
        if device is None:
            return None

        try:
            val = getattr(device, self._sensor_type)
            if not val:
                return None
            return round(int(val) / 1000000, 2)
        except (ValueError, TypeError, AttributeError):
            return None
