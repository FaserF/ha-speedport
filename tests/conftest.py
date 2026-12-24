"""Pytest configuration and fixtures for the Speedport integration tests."""

import asyncio
import importlib.machinery
import inspect
import sys
from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock

import pytest


def pytest_pyfunc_call(pyfuncitem):
    """Run async test functions."""
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        asyncio.run(
            pyfuncitem.obj(
                *[pyfuncitem.funcargs[arg] for arg in pyfuncitem._fixtureinfo.argnames]
            )
        )
        return True


# Provide minimal real classes for common HA base classes to support dataclasses
@dataclass(frozen=True)
class MockEntityDescription:
    key: str = ""
    name: str | None = None
    icon: str | None = None
    entity_category: Any | None = None
    translation_key: str | None = None
    device_class: Any | None = None
    state_class: Any | None = None
    native_unit_of_measurement: str | None = None


class MockEntity:
    """Base class for all mocked HA entities."""

    def __init__(self, *args, **kwargs):
        pass

    _attr_unique_id: str | None = None
    _attr_name: str | None = None
    _attr_available: bool = True
    _attr_entity_registry_enabled_default: bool = True

    @property
    def unique_id(self) -> str | None:
        return self._attr_unique_id

    @property
    def name(self) -> str | None:
        return self._attr_name

    @property
    def available(self) -> bool:
        return self._attr_available

    @property
    def entity_registry_enabled_default(self) -> bool:
        return self._attr_entity_registry_enabled_default

    async def async_added_to_hass(self) -> None:
        pass

    def async_write_ha_state(self) -> None:
        pass

    def async_on_remove(self, func) -> None:
        pass


class MockCoordinator:
    """Base class for all mocked HA coordinators."""

    def __init__(self, *args, **kwargs):
        self.hass = args[0] if args else kwargs.get("hass")
        self.data = None
        self.last_update_success = True

    def __class_getitem__(cls, item):
        return cls


# Create a module factory to avoid MagicMock issues
def create_mock_module(name, attributes):
    mock = MagicMock()
    mock.__spec__ = importlib.machinery.ModuleSpec(name, None, is_package=True)
    mock.__path__ = []
    for attr, val in attributes.items():
        setattr(mock, attr, val)
    sys.modules[name] = mock
    return mock


# Setup mocks
ha_root = create_mock_module("homeassistant", {})
create_mock_module("homeassistant.components", {})
create_mock_module("homeassistant.helpers.entity", {"Entity": MockEntity})
create_mock_module(
    "homeassistant.components.sensor",
    {
        "SensorEntity": MockEntity,
        "SensorEntityDescription": MockEntityDescription,
        "SensorDeviceClass": MagicMock(),
        "SensorStateClass": MagicMock(),
    },
)
create_mock_module(
    "homeassistant.components.binary_sensor",
    {
        "BinarySensorEntity": MockEntity,
        "BinarySensorEntityDescription": MockEntityDescription,
        "BinarySensorDeviceClass": MagicMock(),
    },
)
create_mock_module(
    "homeassistant.components.switch",
    {
        "SwitchEntity": MockEntity,
        "SwitchEntityDescription": MockEntityDescription,
    },
)
create_mock_module(
    "homeassistant.components.button",
    {
        "ButtonEntity": MockEntity,
        "ButtonEntityDescription": MockEntityDescription,
    },
)
create_mock_module(
    "homeassistant.components.update",
    {
        "UpdateEntity": MockEntity,
        "UpdateDeviceClass": MagicMock(FIRMWARE="firmware"),
        "UpdateEntityFeature": MagicMock(INSTALL=1),
    },
)
create_mock_module(
    "homeassistant.components.image",
    {
        "ImageEntity": MockEntity,
    },
)
create_mock_module(
    "homeassistant.components.device_tracker",
    {
        "ScannerEntity": MockEntity,
        "SourceType": MagicMock(ROUTER="router"),
    },
)


class MockCoordinatorEntity(MockEntity):
    """Base class for mocked CoordinatorEntity."""

    def __init__(self, coordinator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.coordinator = coordinator
        self.hass = getattr(coordinator, "hass", None)

    def __class_getitem__(cls, item):
        return cls

    @property
    def available(self) -> bool:
        return getattr(self.coordinator, "last_update_success", True)


create_mock_module(
    "homeassistant.helpers.update_coordinator",
    {
        "DataUpdateCoordinator": MockCoordinator,
        "CoordinatorEntity": MockCoordinatorEntity,
        "UpdateFailed": Exception,
    },
)


class MockSegnoQR:
    def save(self, buf, kind="png", border=2, scale=10):
        buf.write(b"\x89PNG\r\n\x1a\nfake_png_data")


mock_segno = create_mock_module(
    "segno",
    {
        "make": lambda s: MockSegnoQR(),
    },
)


def _mock_redact(data: Any, to_redact: set[str]) -> Any:
    if isinstance(data, dict):
        return {
            k: ("**REDACTED**" if k in to_redact else _mock_redact(v, to_redact))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_mock_redact(item, to_redact) for item in data]
    return data


create_mock_module(
    "homeassistant.components.diagnostics",
    {
        "async_redact_data": _mock_redact,
    },
)


class _MockConfigFlow:
    """Minimal ConfigFlow stub supporting domain= and flow helpers."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__()

    def __init__(self) -> None:
        self.hass: Any = None
        self.context: dict[str, Any] = {}
        self._unique_id: str | None = None

    async def async_set_unique_id(self, unique_id: str | None = None) -> None:
        self._unique_id = unique_id

    def _abort_if_unique_id_configured(self) -> None:
        pass

    def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "form", **kwargs}

    def async_show_menu(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "menu", **kwargs}

    def async_create_entry(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "create_entry", **kwargs}

    def async_abort(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "abort", **kwargs}

    def async_update_reload_and_abort(
        self, entry: Any, **kwargs: Any
    ) -> dict[str, Any]:
        return {
            "type": "abort",
            "reason": "reconfigure_successful",
            "entry": entry,
            **kwargs,
        }


class _MockOptionsFlow:
    """Minimal OptionsFlow stub."""

    def __init__(self) -> None:
        self.hass: Any = None

    def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "form", **kwargs}

    def async_show_menu(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "menu", **kwargs}

    def async_create_entry(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "create_entry", **kwargs}


class ConfigEntryAuthFailed(Exception):
    """Mock ConfigEntryAuthFailed."""


class HomeAssistantError(Exception):
    """Mock HomeAssistantError."""


create_mock_module(
    "homeassistant.config_entries",
    {
        "ConfigFlow": _MockConfigFlow,
        "OptionsFlow": _MockOptionsFlow,
        "OptionsFlowWithReload": _MockOptionsFlow,
        "ConfigEntry": MagicMock,
        "ConfigFlowResult": dict,
        "SOURCE_IMPORT": "import",
    },
)
create_mock_module(
    "homeassistant.exceptions",
    {
        "ConfigEntryAuthFailed": ConfigEntryAuthFailed,
        "HomeAssistantError": HomeAssistantError,
    },
)
const_mock = create_mock_module(
    "homeassistant.const",
    {
        "CONF_HOST": "host",
        "CONF_PASSWORD": "password",
        "Platform": MagicMock(
            BINARY_SENSOR="binary_sensor",
            BUTTON="button",
            DEVICE_TRACKER="device_tracker",
            IMAGE="image",
            SENSOR="sensor",
            SWITCH="switch",
            UPDATE="update",
        ),
    },
)

# Mock other essential modules
essential_modules = [
    "homeassistant.components.frontend",
    "homeassistant.components.panel_custom",
    "homeassistant.helpers",
    "homeassistant.helpers.device_registry",
    "homeassistant.helpers.entity_platform",
    "homeassistant.helpers.typing",
    "homeassistant.helpers.aiohttp_client",
    "homeassistant.helpers.config_validation",
    "homeassistant.helpers.service",
    "homeassistant.helpers.issue_registry",
    "homeassistant.helpers.selector",
    "homeassistant.util",
    "homeassistant.util.hass_dict",
]

dr_mock = create_mock_module(
    "homeassistant.helpers.device_registry",
    {
        "DeviceInfo": dict,
        "CONNECTION_NETWORK_MAC": "mac",
        "async_get": MagicMock(),
    },
)

for mod in essential_modules:
    if mod not in sys.modules:
        m = MagicMock()
        m.__spec__ = importlib.machinery.ModuleSpec(mod, None, is_package=True)
        m.__path__ = []
        sys.modules[mod] = m

sys.modules["homeassistant.helpers"].device_registry = dr_mock

# homeassistant.core.callback should be a pass-through decorator
core_mock = create_mock_module(
    "homeassistant.core",
    {
        "SupportsResponse": MagicMock(ONLY="only"),
    },
)
core_mock.callback = lambda x: x

ha_root.config_entries = sys.modules["homeassistant.config_entries"]
ha_root.exceptions = sys.modules["homeassistant.exceptions"]
ha_root.const = sys.modules["homeassistant.const"]
ha_root.helpers = sys.modules["homeassistant.helpers"]
ha_root.components = sys.modules["homeassistant.components"]
ha_root.core = core_mock

try:
    import faserf_ha_templates.panel_loader  # noqa: F401
except ImportError:
    create_mock_module("faserf_ha_templates", {})
    create_mock_module("faserf_ha_templates.panel_loader", {})


@pytest.fixture
def hass():
    """Mock hass fixture."""
    mock = MagicMock()
    mock.data = {}
    return mock
