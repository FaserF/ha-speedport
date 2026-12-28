"""Update platform for Telekom Speedport integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .backup_service import async_create_backup_snapshot
from .const import DATA_COORDINATOR, DOMAIN
from .coordinator import SpeedportDataCoordinator
from .entity import SpeedportEntity
from .self_update_base import async_setup_self_update

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Speedport update entities."""
    coordinator: SpeedportDataCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]

    async_add_entities([SpeedportUpdateEntity(coordinator)])
    await async_setup_self_update(hass, entry, async_add_entities)


class SpeedportUpdateEntity(SpeedportEntity, UpdateEntity):
    """Speedport update entity."""

    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.BACKUP
    _attr_name = "Firmware Update"
    _attr_should_poll = False

    def __init__(self, coordinator: SpeedportDataCoordinator) -> None:
        """Initialize the update entity."""
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_update"

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        """Compare latest against installed without triggering downgrade prompts."""
        from .update_base import version_is_newer as _base_version_is_newer

        return _base_version_is_newer(
            latest_version,
            installed_version,
            has_update_hint=(
                self.coordinator.data.update_available
                if self.coordinator.data is not None
                else None
            ),
        )

    @property
    def installed_version(self) -> str | None:
        """Return the installed version."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.firmware_version or None

    @property
    def latest_version(self) -> str | None:
        """Return the latest version."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.latest_version or self.installed_version

    @property
    def in_progress(self) -> bool:
        """Return if update is in progress."""
        return False

    async def async_install(
        self, version: str | None, backup: bool, **kwargs: Any
    ) -> None:
        """Install an update."""
        entry = self.coordinator.config_entry
        auto_backup = bool(entry.options.get("auto_backup", True)) if entry else True
        if backup or auto_backup:
            await async_create_backup_snapshot(self.hass, pre_update=True)
        _LOGGER.info("Starting firmware update for Speedport")
        await self.coordinator.client.install_update()
        await self.coordinator.async_refresh()
