"""Tests for the Speedport update platform and base entity."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.speedport.const import DATA_COORDINATOR, DOMAIN
from custom_components.speedport.entity import SpeedportEntity
from custom_components.speedport.models import SpeedportData
from custom_components.speedport.update import SpeedportUpdateEntity, async_setup_entry


@pytest.mark.asyncio
async def test_update_entity_and_base_entity(hass: HomeAssistant):
    """Test SpeedportUpdateEntity lifecycle, properties, install, and SpeedportEntity."""
    entry = MagicMock(entry_id="test_entry")
    entry.data = {"host": "192.168.178.1"}

    coordinator = MagicMock()
    coordinator.config_entry = entry
    coordinator.last_update_success = True
    coordinator.client = AsyncMock()
    coordinator.async_refresh = AsyncMock()
    coordinator.async_add_listener = MagicMock(return_value=lambda: None)
    coordinator.data = SpeedportData(
        device_name="Speedport Smart 4",
        firmware_version="010139.3.5.001.0",
        latest_version="010139.4.0.000.0",
        update_available=True,
        mac="aa:bb:cc:dd:ee:ff",
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {DATA_COORDINATOR: coordinator}

    added: list[SpeedportUpdateEntity] = []
    with patch(
        "custom_components.speedport.update.async_setup_self_update",
        new=AsyncMock(),
    ) as mock_self_update:
        await async_setup_entry(hass, entry, lambda ents: added.extend(ents))

    mock_self_update.assert_awaited_once()
    assert len(added) == 1
    entity = added[0]

    assert entity.unique_id == "test_entry_update"
    assert entity.installed_version == "010139.3.5.001.0"
    assert entity.latest_version == "010139.4.0.000.0"
    assert entity.in_progress is False
    assert entity.update_available is True
    assert entity.available is True

    info = entity.device_info
    assert info is not None
    assert info["identifiers"] == {(DOMAIN, "test_entry")}
    assert info["connections"] == {("mac", "aa:bb:cc:dd:ee:ff")}
    assert info["sw_version"] == "010139.3.5.001.0"

    await entity.async_added_to_hass()
    coordinator.async_add_listener.assert_called_once_with(entity.async_write_ha_state)

    await entity.async_install("010139.4.0.000.0", backup=False)
    coordinator.client.install_update.assert_awaited_once()
    coordinator.async_refresh.assert_awaited_once()

    # None data edge cases
    coordinator.data = None
    assert entity.installed_version is None
    assert entity.latest_version is None
    assert entity.update_available is False

    base = SpeedportEntity(coordinator)
    base_info = base.device_info
    assert base_info is not None
    assert base_info["connections"] == set()
    assert base_info["name"] == "Speedport"
