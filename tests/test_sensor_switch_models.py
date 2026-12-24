"""Additional tests for sensor, switch, and models modules."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.speedport.const import DATA_CLIENT, DATA_COORDINATOR, DOMAIN
from custom_components.speedport.models import SpeedportData, WlanDevice, _format_mac
from custom_components.speedport.sensor import (
    SENSORS,
    SpeedportMeshNodeSensor,
    SpeedportSensor,
)
from custom_components.speedport.sensor import (
    async_setup_entry as async_setup_sensors,
)
from custom_components.speedport.switch import SpeedportSwitch
from custom_components.speedport.switch import async_setup_entry as async_setup_switches


def test_models_mac_and_from_dict():
    """Test _format_mac, WlanDevice.from_dict, and SpeedportData helpers."""
    assert _format_mac("AA-BB-CC-DD-EE-FF") == "aa:bb:cc:dd:ee:ff"
    assert _format_mac("AABBCCDDEEFF") == "aa:bb:cc:dd:ee:ff"
    assert _format_mac("INVALID") == "invalid"

    dev = WlanDevice.from_dict(
        {
            "mdevice_mac": "11-22-33-44-55-66",
            "mdevice_name": "LivingRoom",
            "mdevice_ipv4": "192.0.2.30",
            "mdevice_connected": "1",
            "mdevice_downspeed": "50000000",
            "mdevice_upspeed": "25000000",
            "mdevice_type": "2",
        }
    )
    assert dev.mac == "11:22:33:44:55:66"
    assert dev.hostname == "LivingRoom"
    assert dev.connected is True

    data = SpeedportData(devices=[dev], raw={"foo": "bar"})
    assert data.get("foo") == "bar"
    assert data.get("missing", 42) == 42
    assert data.get_device("11:22:33:44:55:66") is dev
    assert data.get_device("00:00:00:00:00:00") is None


@pytest.mark.asyncio
async def test_sensor_lte_filter_mesh_and_attributes(hass: HomeAssistant):
    """Test sensor LTE filtering, mesh node sensors, computed values, and attributes."""
    entry = MagicMock(entry_id="test_entry")
    entry.data = {"host": "192.0.2.1"}
    entry.async_on_unload = MagicMock()

    mesh = WlanDevice(
        mac="02:00:00:00:00:10",
        hostname="MeshBox",
        ip="192.0.2.50",
        type="2",
        connected=True,
        downspeed="120000000",
        upspeed="45000000",
    )
    client_dev = WlanDevice(
        mac="02:00:00:00:00:11",
        hostname="Phone",
        ip="192.0.2.51",
        type="wlan",
        connected=True,
    )

    data = SpeedportData(
        device_name="Speedport W 724V",
        mac="00:11:22:33:44:55",
        use_lte=False,
        dsl_downstream=100000,
        devices=[mesh, client_dev],
        calls=[
            {
                "date": "2026-01-01",
                "number": "0171123456",
                "name": "Alice",
                "type": "missed",
            }
        ],
        raw={"model_name": "W 724V Typ B", "dns_v4": ""},
    )

    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.data = data
    listeners = []
    coordinator.async_add_listener = lambda cb: (listeners.append(cb), lambda: None)[1]

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {DATA_COORDINATOR: coordinator}

    batches: list[list] = []
    await async_setup_sensors(hass, entry, lambda ents: batches.append(list(ents)))

    base = batches[0]
    keys = {s.entity_description.key for s in base}
    assert "ex5g_signal_5g" not in keys
    assert "lte_signal" not in keys

    # Check computed and numeric sensors
    dev_count = next(
        s for s in base if s.entity_description.key == "connected_devices_count"
    )
    assert dev_count.native_value == 2
    assert len(dev_count.extra_state_attributes["devices"]) == 2

    calls = next(s for s in base if s.entity_description.key == "calls")
    assert calls.native_value == 1
    assert calls.extra_state_attributes["calls"] == [
        {"date": "2026-01-01", "type": "missed"}
    ]

    router_state = next(s for s in base if s.entity_description.key == "router_state")
    assert router_state.extra_state_attributes["model_name"] == "W 724V Typ B"
    await router_state.async_added_to_hass()

    dsl_down = next(s for s in base if s.entity_description.key == "dsl_downstream")
    assert dsl_down.native_value == 100000
    assert dsl_down.extra_state_attributes == {}

    dns_v4 = next(s for s in base if s.entity_description.key == "dns_v4")
    assert dns_v4.native_value is None  # empty string -> None

    # Invalid numeric rate
    data.dsl_downstream = "bad"  # type: ignore[assignment]
    assert dsl_down.native_value is None

    # Mesh node sensors
    mesh_sensors = batches[1]
    assert len(mesh_sensors) == 2
    down_s = next(m for m in mesh_sensors if m._sensor_type == "downspeed")
    up_s = next(m for m in mesh_sensors if m._sensor_type == "upspeed")
    assert down_s.native_value == 120.0
    assert up_s.native_value == 45.0

    # Invalid / empty / None coordinator data for mesh & normal sensors
    mesh.downspeed = "invalid"
    assert down_s.native_value is None
    mesh.downspeed = ""
    assert down_s.native_value is None
    coordinator.data = None
    assert router_state.native_value is None
    assert router_state.extra_state_attributes == {}
    assert down_s.native_value is None
    orphan_mesh = SpeedportMeshNodeSensor(coordinator, "02:00:00:00:00:ff", "downspeed")
    assert orphan_mesh.native_value is None

    # Verify SENSORS still intact
    assert isinstance(SpeedportSensor(coordinator, SENSORS[0]), SpeedportSensor)


@pytest.mark.asyncio
async def test_switch_office_filter_is_on_and_actions(hass: HomeAssistant):
    """Test switch setup filtering wifi_office, is_on states, and guest/office actions."""
    entry = MagicMock(entry_id="switch_entry")
    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.async_request_refresh = AsyncMock()
    coordinator.async_add_listener = MagicMock(return_value=lambda: None)
    coordinator.data = SpeedportData(
        use_wlan=True,
        wlan_guest_active=False,
        wlan_office_active=None,
    )
    client = AsyncMock()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        DATA_COORDINATOR: coordinator,
        DATA_CLIENT: client,
    }

    added: list[SpeedportSwitch] = []
    await async_setup_switches(hass, entry, lambda ents: added.extend(ents))
    assert {s.entity_description.key for s in added} == {"wifi", "wifi_guest"}

    wifi = next(s for s in added if s.entity_description.key == "wifi")
    guest = next(s for s in added if s.entity_description.key == "wifi_guest")
    assert wifi.is_on is True
    assert guest.is_on is False
    await wifi.async_added_to_hass()

    await guest.async_turn_on()
    client.set_wifi_guest.assert_awaited_with(True)
    await guest.async_turn_off()
    client.set_wifi_guest.assert_awaited_with(False)

    # Now enable wifi_office and test its turn on/off + None data
    coordinator.data.wlan_office_active = True
    added.clear()
    await async_setup_switches(hass, entry, lambda ents: added.extend(ents))
    office = next(s for s in added if s.entity_description.key == "wifi_office")
    assert office.is_on is True
    await office.async_turn_on()
    client.set_wifi_office.assert_awaited_with(True)
    await office.async_turn_off()
    client.set_wifi_office.assert_awaited_with(False)

    coordinator.data.wlan_office_active = None
    assert office.is_on is None
    coordinator.data = None
    assert office.is_on is None
