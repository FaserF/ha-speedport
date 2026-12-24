"""Tests for the Speedport binary sensor platform."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.speedport.binary_sensor import (
    BINARY_SENSORS,
    SpeedportBinarySensor,
    SpeedportMeshNodeBinarySensor,
    async_setup_entry,
)
from custom_components.speedport.const import DATA_COORDINATOR, DOMAIN
from custom_components.speedport.models import SpeedportData, WlanDevice


@pytest.mark.asyncio
async def test_binary_sensor_setup_filters_lte_and_adds_mesh(hass: HomeAssistant):
    """Test binary sensor setup filters LTE tunnels when use_lte is False and tracks mesh nodes."""
    entry = MagicMock(entry_id="test_entry")
    entry.data = {"host": "192.168.178.1"}
    unloads: list = []
    entry.async_on_unload = lambda cb: unloads.append(cb)

    mesh_dev = WlanDevice(
        mac="AA:BB:CC:DD:EE:01",
        hostname="SpeedHomeWiFi",
        type="2",
        connected=True,
    )
    slave_dev = WlanDevice(
        mac="AA:BB:CC:DD:EE:02",
        hostname="",
        type="1",
        slave="1",
        connected=False,
    )

    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.last_update_success = True
    coordinator.data = SpeedportData(
        use_lte=False,
        dualstack=True,
        devices=[mesh_dev],
        raw={"onlinestatus": "online", "dsl_link_status": "offline", "use_wlan": "1"},
    )
    listeners: list = []
    coordinator.async_add_listener = lambda cb: (listeners.append(cb), lambda: None)[1]

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {DATA_COORDINATOR: coordinator}

    added_batches: list[list] = []
    await async_setup_entry(hass, entry, lambda ents: added_batches.append(list(ents)))

    assert len(added_batches) == 2
    base_entities = added_batches[0]
    keys = {e.entity_description.key for e in base_entities}
    assert "online" in keys
    assert "dsl_tunnel" not in keys
    assert "lte_tunnel" not in keys
    assert "hybrid_tunnel" not in keys

    dualstack = next(
        e for e in base_entities if e.entity_description.key == "dualstack"
    )
    assert dualstack.entity_registry_enabled_default is False
    assert dualstack.is_on is True

    online = next(e for e in base_entities if e.entity_description.key == "online")
    assert online.is_on is True
    await online.async_added_to_hass()

    dsl = next(e for e in base_entities if e.entity_description.key == "dsl_link")
    assert dsl.is_on is False

    mesh_entities = added_batches[1]
    assert len(mesh_entities) == 1
    assert isinstance(mesh_entities[0], SpeedportMeshNodeBinarySensor)
    assert mesh_entities[0].is_on is True
    assert mesh_entities[0].name == "SpeedHomeWiFi Online Status"

    # Trigger listener with a new slave mesh device
    coordinator.data.devices = [mesh_dev, slave_dev]
    for cb in listeners:
        cb()

    assert len(added_batches) == 3
    assert added_batches[2][0].name == "aa:bb:cc:dd:ee:02 Online Status"
    assert added_batches[2][0].is_on is False


def test_binary_sensor_edge_cases():
    """Test SpeedportBinarySensor and SpeedportMeshNodeBinarySensor with missing data."""
    entry = MagicMock(entry_id="test_entry")
    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.data = None

    desc = next(d for d in BINARY_SENSORS if d.key == "online")
    sensor = SpeedportBinarySensor(coordinator, desc)
    assert sensor.is_on is None

    mesh = SpeedportMeshNodeBinarySensor(coordinator, "AA:BB:CC:DD:EE:03")
    assert mesh.is_on is False

    coordinator.data = SpeedportData(raw={})
    assert sensor.is_on is None
    assert mesh.is_on is False


@pytest.mark.asyncio
async def test_binary_sensor_lte_enabled_includes_tunnels(hass: HomeAssistant):
    """Test tunnel binary sensors are created when use_lte is True."""
    entry = MagicMock(entry_id="lte_entry")
    entry.data = {"host": "192.168.178.1"}
    entry.async_on_unload = MagicMock()

    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.data = None
    coordinator.async_add_listener = MagicMock(return_value=lambda: None)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {DATA_COORDINATOR: coordinator}

    added: list = []
    await async_setup_entry(hass, entry, lambda ents: added.extend(ents))
    keys = {e.entity_description.key for e in added}
    assert {"dsl_tunnel", "lte_tunnel", "hybrid_tunnel"}.issubset(keys)
