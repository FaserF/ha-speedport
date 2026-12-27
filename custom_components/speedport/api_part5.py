"""Extracted methods (part 5) for SpeedportClient."""

from __future__ import annotations

import logging
import re
from contextlib import suppress
from typing import TYPE_CHECKING, Any

import aiohttp

from .models import (
    SpeedportConnectionError,
)
from .xmo import (
    SagemcomXmoClient,
)

_LOGGER = logging.getLogger(__name__)
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")

from .api import _parse_response  # noqa: E402


class _SpeedportClientPart5Mixin:
    """Mixin part 5 for SpeedportClient."""

    if TYPE_CHECKING:
        _base_url: str
        _cached_httokens: dict[str, str]
        _encrypted_mode: bool | None
        _host: str
        _logged_in: bool
        _login_key: str | None
        _token: str | None
        _password: str
        _post_json: Any
        _sagemcom_client: Any
        _session: Any
        _use_https: bool
        _xmo_api_detected: bool | None

    async def _uses_sagemcom_xmo(self) -> bool:
        """Detect the verified SHA512 XMO login used by Speedport Pro Plus."""
        if self._xmo_api_detected is not None:
            return self._xmo_api_detected

        url = f"{self._base_url}/6.5/gui/js/gui-core.js"
        try:
            async with self._session.get(
                url,
                ssl=False,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                self._maybe_upgrade_https(response)
                if response.status != 200:
                    self._xmo_api_detected = False
                    return False
                source = await response.text(errors="replace")
        except (TimeoutError, aiohttp.ClientError) as err:
            raise SpeedportConnectionError(
                f"Unable to inspect router API at {self._host}: {type(err).__name__}: {err}" if str(err).strip() else f"Unable to inspect router API at {self._host}: {type(err).__name__}"
            ) from err

        sha512_enabled = re.search(r"GUI_ACTIVATE_SHA512ENCODE_OPT\s*:\s*1", source)
        salt_match = re.search(r"""GUI_PASSWORD_SALT\s*:\s*["']([^"']*)["']""", source)
        self._xmo_api_detected = (
            "XMO_REMOTE_HOST" in source
            and sha512_enabled is not None
            and salt_match is not None
            and salt_match.group(1) == ""
        )
        return self._xmo_api_detected

    def _create_sagemcom_client(self) -> SagemcomXmoClient:
        """Create a client for the router's native XMO API."""
        return SagemcomXmoClient(
            host=self._host,
            password=self._password,
            session=self._session,
            use_https=self._use_https,
        )

    async def logout(self) -> None:
        """Log out from the Speedport."""
        if not self._logged_in:
            return
        if self._sagemcom_client is not None:
            try:
                await self._sagemcom_client.logout()
            except Exception as exc:
                _LOGGER.debug("XMO logout failed: %s", exc)
            finally:
                self._logged_in = False
            return
        try:
            # Use unencrypted logout POST — the encrypted variant (auth=True) consistently
            # fails with "MAC check failed" on the Smart 4R Typ B when the session has
            # drifted during a poll cycle.  The plain POST is sufficient to release the
            # router's single-session slot.
            referer = "html/content/overview/index.html"
            with suppress(Exception):
                res = await self._post_json(
                    "data/Login.json",
                    {"logout": "byby"},
                    referer=referer,
                    auth=False,
                )
                _LOGGER.debug("Logout response: %s", res)
        except Exception as exc:
            _LOGGER.debug("Logout failed: %s", exc)
        finally:
            self._logged_in = False
            self._login_key = None
            self._token = None
            self._cached_httokens.clear()
            if (
                hasattr(self._session, "cookie_jar")
                and self._session.cookie_jar is not None
            ):
                with suppress(Exception):
                    self._session.cookie_jar.clear_domain(self._host)
                with suppress(Exception):
                    self._session.cookie_jar.clear()
            # Close all pooled TCP connections to this router host.
            # The Smart 4R Typ B tracks sessions at the TCP level — an open keep-alive
            # connection keeps the session slot occupied even after a cookie logout.
            # Closing the connector's cached connections ensures the router can
            # immediately free its session slot for the Telekom Zuhause / MeinMagenta app.
            with suppress(Exception):
                connector = getattr(self._session, "connector", None)
                if connector is not None and hasattr(connector, "_conns"):
                    # aiohttp TCPConnector stores connections keyed by (host, port, ssl)
                    keys_to_close = [
                        k for k in connector._conns if self._host in str(k)
                    ]
                    for key in keys_to_close:
                        for proto in connector._conns.pop(key, []):
                            with suppress(Exception):
                                proto.close()

    async def close(self) -> None:
        """Log out and release the router session.

        The aiohttp session is created by Home Assistant
        (``async_create_clientsession``), which closes it when the config entry
        is unloaded; closing it here only triggers a warning.
        """
        await self.logout()

    @property
    def is_logged_in(self) -> bool:
        """Return True if authenticated."""
        return self._logged_in

    @property
    def use_https(self) -> bool:
        """Return True if HTTPS is enabled or detected via redirect."""
        return self._use_https

    def _maybe_upgrade_https(self, response: Any) -> None:
        """Upgrade client base URL to HTTPS when the router redirects HTTP to HTTPS."""
        if self._use_https:
            return
        resp_url = getattr(response, "url", None)
        if resp_url is not None and getattr(resp_url, "scheme", None) == "https":
            _LOGGER.debug(
                "Speedport host %s redirected to HTTPS, upgrading base URL",
                self._host,
            )
            self._use_https = True
            self._base_url = f"https://{self._host}"
            self._cached_httokens.clear()

    def _req_kwargs(self) -> dict[str, Any]:
        """Default request kwargs with browser-like headers."""
        return {
            "ssl": False,
            "timeout": aiohttp.ClientTimeout(total=10),
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
                # Connection: close — force the router to tear down the TCP connection
                # after each response.  The Smart 4R Typ B tracks sessions at the TCP
                # level: while an HTTP keep-alive connection is open to the router the
                # session slot stays occupied, blocking the Telekom Zuhause app even
                # after a cookie-level logout.
                "Connection": "close",
            },
        }

    async def _get_httoken(
        self, page_url: str, force_refresh: bool = False, no_cache: bool = False
    ) -> str:
        """Fetch a page and extract the httoken CSRF value (Legacy & Modern).

        Tokens are tied to their originating HTML page (Referer) by the router firmware.
        We cache tokens per page URL to avoid redundant HTML page fetches while ensuring
        the token always matches the Referer header expected by the router.
        """
        # Return cached token if already present for this page to avoid redundant HTML page fetches
        if not force_refresh and not no_cache and page_url in self._cached_httokens:
            return self._cached_httokens[page_url]

        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            }
            async with self._session.get(
                page_url,
                headers=headers,
                ssl=False,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                self._maybe_upgrade_https(resp)
                raw = await resp.read()
                text = raw.decode("latin-1", errors="replace")
                if match := re.search(
                    r"(?:_httoken|httoken|_tn)\s*=\s*['\"]?(\d+)", text
                ):
                    token = match.group(1)
                    _LOGGER.debug("Found httoken from %s", page_url)
                    if not no_cache:
                        self._cached_httokens[page_url] = token
                    return token
        except Exception as exc:
            _LOGGER.debug("Could not get httoken from %s: %s", page_url, exc)
        return self._cached_httokens.get(page_url, "")

    async def _get_json(
        self, path: str, referer: str = "", auth: bool = False
    ) -> dict[str, Any]:
        """Perform a GET request and parse the JSON response."""
        url = f"{self._base_url}/{path}"
        kwargs = self._req_kwargs()
        headers = dict(kwargs.get("headers", {}))
        headers["X-Requested-With"] = "XMLHttpRequest"

        if referer:
            ref_url = f"{self._base_url}/{referer}"
            headers["Referer"] = ref_url
            if hasattr(self, "_token") and self._token and not self._encrypted_mode:
                url += f"?_tn={self._token}"
            else:
                token = await self._get_httoken(ref_url)
                if not token and hasattr(self, "_token") and self._token:
                    token = self._token
                if token:
                    url += f"?_tn={token}"
        elif hasattr(self, "_token") and self._token:
            url += f"?_tn={self._token}"
            if not referer:
                headers["Referer"] = f"{self._base_url}/html/login/index.html"

        try:
            async with self._session.get(
                url,
                headers=headers,
                **{k: v for k, v in kwargs.items() if k != "headers"},
            ) as resp:
                self._maybe_upgrade_https(resp)
                text = await resp.text(errors="replace")

                # Robust parsing: if it redirects to login, the token has expired.
                # On modern routers (Smart 4R) the session cookie may still be valid,
                # so we only invalidate the cached tokens rather than forcing a full
                # re-login on every poll cycle.
                if (
                    "Document moved" in text
                    or "login/index.html" in text
                    or "login_index_html" in text
                ):
                    _LOGGER.debug("Session expired or redirected to login for %s", path)
                    self._cached_httokens.clear()
                    self._logged_in = False
                    return {}

                if self._encrypted_mode is None:
                    # Detect mode on first request: if it's hex-only, it's encrypted
                    if (
                        all(c in "0123456789abcdefABCDEF" for c in text.strip())
                        and len(text) > 32
                    ):
                        self._encrypted_mode = True
                    else:
                        self._encrypted_mode = False

                key = (
                    self._login_key if (auth and self._encrypted_mode) else DEFAULT_KEY
                )
                fallback_key = (
                    DEFAULT_KEY
                    if (auth and self._encrypted_mode)
                    else (self._login_key if self._encrypted_mode else None)
                )
                data = _parse_response(text, key=key, fallback_key=fallback_key)

                _LOGGER.debug(
                    "Parsed %d keys from %s: %s",
                    len(data),
                    path,
                    list(data.keys())[:20],
                )

                # If data is empty for Overview, try fallback to Login.json
                if not data and path == "data/Overview.json":
                    _LOGGER.debug("Overview.json empty, trying Login.json fallback")
                    return dict(
                        await self._get_json("data/Login.json", referer=referer)
                    )

                return data
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise SpeedportConnectionError(f"GET {url} failed: {exc}") from exc
