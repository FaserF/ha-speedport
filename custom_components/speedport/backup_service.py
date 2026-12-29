"""Unified create_backup service handler backed by repo-template backup_base."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse

from .backup_base import (
    CONF_BACKUP_RETENTION_DAYS,
    DEFAULT_BACKUP_RETENTION_DAYS,
    SERVICE_CREATE_BACKUP,
    async_write_backup_file,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
_SECRET_KEYS = frozenset({
    "password", "token", "api_key", "access_token", "refresh_token",
    "secret", "client_secret", "private_key", "authorization", "cookie", "env",
})


def _redact(obj: Any) -> Any:
    """Recursively redact secret fields before persisting a configuration backup."""
    if isinstance(obj, dict):
        return {
            str(k): ("**REDACTED**" if str(k).lower() in _SECRET_KEYS else _redact(v))
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [_redact(item) for item in obj]
    if hasattr(obj, "model_dump"):
        return _redact(obj.model_dump())
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)


def _collect_snapshot(hass: HomeAssistant) -> dict[str, Any]:
    entries_data: dict[str, Any] = {}
    domain_data = hass.data.get(DOMAIN) or {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        coord = getattr(entry, "runtime_data", None) or domain_data.get(entry.entry_id)
        if isinstance(coord, dict):
            coord = coord.get("coordinator") or coord
        raw_data = getattr(coord, "data", None)
        entries_data[entry.entry_id] = {
            "title": entry.title,
            "data": _redact(raw_data),
        }
    return {"domain": DOMAIN, "entries": entries_data}


async def async_create_backup_snapshot(
    hass: HomeAssistant,
    *,
    pre_update: bool = False,
    stem: str | None = None,
) -> dict[str, Any]:
    """Write a redacted JSON backup snapshot under /config/backups/<domain>/."""
    entries = hass.config_entries.async_entries(DOMAIN)
    ret_days = DEFAULT_BACKUP_RETENTION_DAYS
    if entries:
        opts: dict[str, Any] = dict(entries[0].options) if entries[0].options else {}
        ret_days = int(opts.get(CONF_BACKUP_RETENTION_DAYS, DEFAULT_BACKUP_RETENTION_DAYS))
    payload = _collect_snapshot(hass)
    return await async_write_backup_file(
        hass,
        DOMAIN,
        stem or f"{DOMAIN}_snapshot",
        payload,
        extension="json",
        retention_days=ret_days,
        pre_update=pre_update,
        metadata={"entries_count": len(payload["entries"])},
    )


def async_register_backup_service(hass: HomeAssistant) -> None:
    """Register <domain>.create_backup service once."""
    if hass.services.has_service(DOMAIN, SERVICE_CREATE_BACKUP):
        return

    async def _handle_create_backup(call: ServiceCall) -> dict[str, Any]:
        return await async_create_backup_snapshot(
            hass,
            pre_update=bool(call.data.get("pre_update", False)),
            stem=call.data.get("label") or None,
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE_BACKUP,
        _handle_create_backup,
        supports_response=SupportsResponse.OPTIONAL,
    )
