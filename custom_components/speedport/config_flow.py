"""Config flow for the Telekom Speedport integration."""

from __future__ import annotations

import logging
from typing import Any

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol  # type: ignore[no-redef]
from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.helpers import aiohttp_client
from yarl import URL

from .api import SpeedportAuthError, SpeedportClient, SpeedportConnectionError
from .config_flow_base import (
    BaseConfigFlow,
    BaseOptionsFlow,
    async_get_lan_gateways,
    build_boolean_selector,
    build_number_selector,
    build_password_selector,
    probe_candidate_hosts,
)
from .const import (
    CONF_ENABLE_DEVICE_TRACKER,
    CONF_LOGOUT_AFTER_FETCH,
    CONF_PASSWORD,
    CONF_UPDATE_INTERVAL,
    CONF_USE_HTTPS,
    DEFAULT_HOST,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_PASSWORD): build_password_selector(),
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=3600)
        ),
    }
)


class SpeedportConfigFlow(BaseConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Handle the config flow for Speedport."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if host.startswith(("http://", "https://")):
                url = URL(host)
                use_https = url.scheme == "https"
                host = url.host or host
                if url.port and (
                    (use_https and url.port != 443)
                    or (not use_https and url.port != 80)
                ):
                    host = f"{host}:{url.port}"
            else:
                host = host.rstrip("/")
                use_https = False

            password = user_input[CONF_PASSWORD]

            session = aiohttp_client.async_create_clientsession(self.hass)
            client = SpeedportClient(
                host=host, password=password, session=session, use_https=use_https
            )

            try:
                await client.login()
                data = await client.get_all_data()
            except SpeedportAuthError:
                errors["base"] = "invalid_auth"
            except (SpeedportConnectionError, Exception) as err:
                _LOGGER.exception("Unexpected error connecting to Speedport: %s", err)
                errors["base"] = "cannot_connect"
            else:
                device_name = data.device_name or "Speedport"
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()
                return await self.async_finish_with_privacy(
                    title=device_name,
                    data={
                        CONF_HOST: host,
                        CONF_PASSWORD: password,
                        CONF_USE_HTTPS: client.use_https,
                    },
                )

        suggested_host = DEFAULT_HOST
        if user_input is None:
            gateways = await async_get_lan_gateways(self.hass)
            candidates = ["speedport.ip", "192.168.2.1", *gateways]
            found = await probe_candidate_hosts(candidates, 80, timeout=0.5)
            if found:
                suggested_host = found
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=suggested_host): str,
                vol.Required(CONF_PASSWORD): build_password_selector(),
            }
        )
        return self.async_show_start_screen(schema, errors=errors)

    async def async_step_dhcp(
        self, discovery_info: Any
    ) -> config_entries.ConfigFlowResult:
        """Handle DHCP discovery for Telekom Speedport routers."""
        ip = str(getattr(discovery_info, "ip", "") or DEFAULT_HOST).strip()
        await self.async_set_unique_id(ip)
        self._abort_if_unique_id_configured()
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=ip): str,
                vol.Required(CONF_PASSWORD): build_password_selector(),
            }
        )
        return self.async_show_start_screen(
            schema, discovery_status=f"Speedport detected at {ip}"
        )

    async def async_step_ssdp(
        self, discovery_info: Any
    ) -> config_entries.ConfigFlowResult:
        """Handle SSDP discovery for Telekom Speedport routers."""
        url_str = str(getattr(discovery_info, "ssdp_location", "") or "")
        host = (
            URL(url_str).host
            if url_str.startswith(("http://", "https://"))
            else DEFAULT_HOST
        )
        host = host or DEFAULT_HOST
        await self.async_set_unique_id(host)
        self._abort_if_unique_id_configured()
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=host): str,
                vol.Required(CONF_PASSWORD): build_password_selector(),
            }
        )
        return self.async_show_start_screen(
            schema, discovery_status=f"Speedport detected at {host}"
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle reconfiguration of an existing entry."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if host.startswith(("http://", "https://")):
                url = URL(host)
                use_https = url.scheme == "https"
                host = url.host or host
                if url.port and (
                    (use_https and url.port != 443)
                    or (not use_https and url.port != 80)
                ):
                    host = f"{host}:{url.port}"
            else:
                host = host.rstrip("/")
                use_https = False

            password = user_input[CONF_PASSWORD]

            session = aiohttp_client.async_create_clientsession(self.hass)
            client = SpeedportClient(
                host=host, password=password, session=session, use_https=use_https
            )

            try:
                await client.login()
            except SpeedportAuthError:
                errors["base"] = "invalid_auth"
            except (SpeedportConnectionError, Exception) as err:
                _LOGGER.exception("Unexpected error connecting to Speedport: %s", err)
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data={
                        CONF_HOST: host,
                        CONF_PASSWORD: password,
                        CONF_USE_HTTPS: client.use_https,
                    },
                )

        current_host = reconfigure_entry.data.get(CONF_HOST, DEFAULT_HOST)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=current_host): str,
                    vol.Required(CONF_PASSWORD): build_password_selector(),
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        """Handle reauthentication upon auth failure."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Confirm reauthentication with new password."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            host = reauth_entry.data.get(CONF_HOST, DEFAULT_HOST)
            use_https = reauth_entry.data.get(CONF_USE_HTTPS, False)
            password = user_input[CONF_PASSWORD]

            session = aiohttp_client.async_create_clientsession(self.hass)
            client = SpeedportClient(
                host=host, password=password, session=session, use_https=use_https
            )

            try:
                await client.login()
            except SpeedportAuthError:
                errors["base"] = "invalid_auth"
            except (SpeedportConnectionError, Exception) as err:
                _LOGGER.exception("Unexpected error connecting to Speedport: %s", err)
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data={
                        **reauth_entry.data,
                        CONF_PASSWORD: password,
                        CONF_USE_HTTPS: client.use_https,
                    },
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): build_password_selector(),
                }
            ),
            description_placeholders={
                CONF_HOST: reauth_entry.data.get(CONF_HOST, DEFAULT_HOST)
            },
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow."""
        return SpeedportOptionsFlow(config_entry)


class SpeedportOptionsFlow(BaseOptionsFlow):
    """Handle Speedport options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        super().__init__()

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )
        current_enable_device_tracker = self.config_entry.options.get(
            CONF_ENABLE_DEVICE_TRACKER, True
        )
        current_logout_after_fetch = self.config_entry.options.get(
            CONF_LOGOUT_AFTER_FETCH, False
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_UPDATE_INTERVAL, default=int(current_interval)
                    ): build_number_selector(10, 3600, step=10, unit="s"),
                    vol.Optional(
                        CONF_ENABLE_DEVICE_TRACKER,
                        default=bool(current_enable_device_tracker),
                    ): build_boolean_selector(),
                    vol.Optional(
                        CONF_LOGOUT_AFTER_FETCH,
                        default=bool(current_logout_after_fetch),
                    ): build_boolean_selector(),
                }
            ),
        )
