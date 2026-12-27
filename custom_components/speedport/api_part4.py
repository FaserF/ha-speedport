"""Extracted methods (part 4) for SpeedportClient."""

from __future__ import annotations

import asyncio
import logging
import re
from contextlib import suppress
from hashlib import md5, sha256
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

import aiohttp

from .models import (
    SpeedportAuthError,
    SpeedportConnectionError,
)

_LOGGER = logging.getLogger(__name__)
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")

from .api import _encode, _parse_response  # noqa: E402


class _SpeedportClientPart4Mixin:
    """Mixin part 4 for SpeedportClient."""

    if TYPE_CHECKING:
        _base_url: str
        _encrypted_mode: bool | None
        _cached_httokens: dict[str, str]
        _create_sagemcom_client: Any
        _ensure_auth: Any
        _get_httoken: Any
        _host: str
        _login_key: str | None
        _maybe_upgrade_https: Any
        _password: str
        _req_kwargs: Any
        _sagemcom_client: Any
        _session: Any
        _token: str | None
        _uses_sagemcom_xmo: Any

    async def _post_json(
        self, path: str, data: dict[str, Any], referer: str = "", auth: bool = True
    ) -> dict[str, Any]:
        """Perform a POST request and parse the JSON response."""
        url = f"{self._base_url}/{path}"
        kwargs = self._req_kwargs()
        headers = dict(kwargs.get("headers", {}))
        headers["X-Requested-With"] = "XMLHttpRequest"

        if referer:
            ref_url = f"{self._base_url}/{referer}"
            headers["Referer"] = ref_url
            if hasattr(self, "_token") and self._token and not self._encrypted_mode:
                data = {**data, "_tn": self._token}
            else:
                # Always fetch httoken fresh from the correct referer page for POST requests,
                # unless the caller already supplied an explicit httoken (e.g. Login.json
                # reusing the token from getChallenge so the router does not reset the challenge).
                if "httoken" not in data:
                    token = await self._get_httoken(ref_url, no_cache=True)
                    if not token and hasattr(self, "_token") and self._token:
                        token = self._token
                    if token:
                        data = {
                            **data,
                            "httoken" if self._encrypted_mode else "_tn": token,
                        }
        elif hasattr(self, "_token") and self._token and not self._encrypted_mode:
            data = {**data, "_tn": self._token}

        body_str = urlencode(data)
        key = (
            self._login_key if (auth and self._encrypted_mode) else None
        ) or DEFAULT_KEY
        fallback_key = (
            DEFAULT_KEY
            if (auth and self._encrypted_mode)
            else (self._login_key if self._encrypted_mode else None)
        )

        if self._encrypted_mode:
            body = _encode(body_str, key)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = body_str
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        try:
            req_kwargs = {k: v for k, v in kwargs.items() if k != "headers"}
            req_kwargs.setdefault("timeout", aiohttp.ClientTimeout(total=15))
            async with self._session.post(
                url,
                data=body,
                headers=headers,
                **req_kwargs,
            ) as resp:
                self._maybe_upgrade_https(resp)
                text = await resp.text(errors="replace")

                # Detect session expiry in POST responses (router redirects to login)
                if (
                    "Document moved" in text
                    or "login/index.html" in text
                    or "login_index_html" in text
                ):
                    __LOGGER.debug(
                        "POST session expired or redirected to login for %s", path
                    )
                    self._cached_httokens.clear()
                    self._logged_in = False
                    return {}

                return _parse_response(text, key=key, fallback_key=fallback_key)
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise SpeedportConnectionError(f"POST {url} failed: {exc}") from exc

    async def set_wifi(self, on: bool) -> bool:
        """Turn WiFi on or off."""
        return await self._set_module_state(
            {"use_wlan": "1" if on else "0"},
            referer="html/content/network/wlan_basic.html",
        )

    async def set_wifi_guest(self, on: bool) -> bool:
        """Turn Guest WiFi on or off."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "Guest Wi-Fi control is not available for the Speedport XMO API"
            )
        await self._ensure_auth()
        referer = "html/content/network/wlan_guest.html"
        data = {"wlan_guest_active": "1" if on else "0"}
        try:
            res = await self._post_json(
                "data/WLANBasic.json", data, referer=referer, auth=True
            )
            if res.get("status") == "ok":
                return True
        except Exception as err:
            _LOGGER.debug("Direct module state call failed, falling back: %s", err)
        return await self._set_module_state(data, referer=referer)

    async def set_wifi_office(self, on: bool) -> bool:
        """Turn Office WiFi on or off."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "Office Wi-Fi control is not available for the Speedport XMO API"
            )
        await self._ensure_auth()
        referer = "html/content/network/wlan_office.html"
        data = {"wlan_office_active": "1" if on else "0"}
        try:
            res = await self._post_json(
                "data/WLANBasic.json", data, referer=referer, auth=True
            )
            if res.get("status") == "ok":
                return True
        except Exception as err:
            _LOGGER.debug("Direct module state call failed, falling back: %s", err)
        return await self._set_module_state(data, referer=referer)

    async def _set_module_state(
        self, data: dict[str, str], referer: str = "html/content/overview/index.html"
    ) -> bool:
        """Set a module state via Modules.json."""
        if self._sagemcom_client is not None:
            raise SpeedportConnectionError(
                "Wi-Fi control is not available for the Speedport XMO API"
            )
        await self._ensure_auth()
        result = await self._post_json(
            "data/Modules.json", data, referer=referer, auth=True
        )
        if not result:
            __LOGGER.debug(
                "POST data/Modules.json returned empty, forcing re-login and retry"
            )
            self._logged_in = False
            self._cached_httokens.clear()
            await self.login()
            result = await self._post_json(
                "data/Modules.json", data, referer=referer, auth=True
            )
        return bool(result) or result.get("status") == "ok"

    @staticmethod
    def _extract_login_locked_seconds(result: dict[str, Any]) -> int | None:
        """Extract remaining login lockout seconds from router response, if any."""
        raw_lock = result.get("login_locked")
        if raw_lock in (None, "", 0, "0", False):
            return None
        try:
            lock_secs = int(str(raw_lock).strip())
        except (ValueError, TypeError):
            return None
        return lock_secs if lock_secs > 0 else None

    @classmethod
    def _is_login_locked_or_error(cls, result: dict[str, Any]) -> bool:
        """Return True if login response explicitly reports lockout or auth error."""
        if cls._extract_login_locked_seconds(result) is not None:
            return True
        login_state = str(result.get("login", "")).lower()
        return login_state in (
            "failed",
            "fail",
            "wrong",
            "error",
            "false",
            "denied",
        ) or bool(result.get("login_error"))

    async def _get_challenge(self) -> str | None:
        """Get login challenge (Modern), trying AES-CCM encrypted request first."""
        login_page = f"{self._base_url}/html/login/index.html"
        root_page = f"{self._base_url}/"
        referer_url = login_page
        token = await self._get_httoken(login_page, no_cache=True)
        if not token:
            token = await self._get_httoken(root_page, no_cache=True)
            if token:
                referer_url = root_page

        payload: dict[str, str] = {"getChallenge": "1"}
        if token:
            payload["httoken"] = token
        self._login_httoken: str | None = token or None

        kwargs = self._req_kwargs()
        headers = dict(kwargs.get("headers", {}))
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Referer"] = referer_url
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        encrypted_body = _encode(urlencode(payload), DEFAULT_KEY)

        try:
            req_kwargs = {k: v for k, v in kwargs.items() if k != "headers"}
            req_kwargs.setdefault("timeout", aiohttp.ClientTimeout(total=15))
            async with self._session.post(
                f"{self._base_url}/data/Login.json",
                data=encrypted_body,
                headers=headers,
                **req_kwargs,
            ) as resp:
                self._maybe_upgrade_https(resp)
                text = await resp.text(errors="replace")
                parsed = _parse_response(text, key=DEFAULT_KEY)
                if challenge := parsed.get("challenge"):
                    self._encrypted_mode = True
                    return str(challenge)
        except aiohttp.ClientError as exc:
            raise SpeedportConnectionError(
                f"POST {self._base_url}/data/Login.json failed: {exc}"
            ) from exc
        except Exception as exc:
            __LOGGER.debug("Encrypted getChallenge attempt failed: %s", exc)

        # Fallback to plain challenge request for older firmware / unencrypted models
        plain_data = {"getChallenge": "1"}
        result = await self._post_json(
            "data/Login.json", plain_data, referer="", auth=False
        )
        challenge_val = result.get("challenge")
        return str(challenge_val) if challenge_val else None

    async def login(self) -> None:
        """Authenticate using the protocol exposed by the router firmware."""
        self._logged_in = False
        self._login_key = None

        if await self._uses_sagemcom_xmo():
            if self._sagemcom_client is None:
                self._sagemcom_client = self._create_sagemcom_client()
            await self._sagemcom_client.login()
            self._logged_in = True
            _LOGGER.info(
                "Successfully logged in to Speedport XMO API at %s", self._host
            )
            return

        # First, try to get a challenge (Modern detection)
        try:
            for lock_attempt in range(2):
                challenge = await self._get_challenge()
                if not challenge:
                    break
                self._encrypted_mode = True
                self._login_key = challenge
                # Compute SHA256 hash: challenge:password
                # Some firmwares hash the password as latin-1, so fall back to
                # that encoding when the UTF-8 hash is rejected.
                result: dict[str, Any] = {}
                data: dict[str, str] = {}
                for pw_encoding in ("utf-8", "latin-1"):
                    try:
                        auth_str = f"{challenge}:{self._password}".encode(pw_encoding)
                    except UnicodeEncodeError:
                        continue
                    password_hash = sha256(auth_str).hexdigest()
                    data = {"showpw": "0", "password": password_hash}
                    if getattr(self, "_login_httoken", None):
                        data["httoken"] = str(self._login_httoken)
                    result = await self._post_json(
                        "data/Login.json",
                        data,
                        referer="html/login/index.html",
                        auth=False,
                    )
                    if result.get("login") == "success" or self._password.isascii():
                        break
                if result.get(
                    "login"
                ) != "success" and not self._is_login_locked_or_error(result):
                    result = await self._post_json(
                        "data/Login.json", data, referer="", auth=False
                    )

                lock_seconds = self._extract_login_locked_seconds(result)
                if lock_seconds is not None and lock_seconds > 0:
                    if lock_attempt == 0 and lock_seconds <= 15:
                        __LOGGER.debug(
                            "Speedport login temporarily locked for %ss; waiting to retry",
                            lock_seconds,
                        )
                        await asyncio.sleep(lock_seconds + 1)
                        continue
                    raise SpeedportAuthError(
                        f"Speedport login is locked for {lock_seconds} seconds"
                    )

                if result.get("login") == "success":
                    self._logged_in = True
                    _LOGGER.info(
                        "Successfully logged in (SHA256 mode) to %s", self._host
                    )
                    # Prime the httoken cache once after login so that subsequent
                    # _get_json calls don't each need to load a full HTML page.
                    # This reduces HTTP requests per poll from ~18 to ~8.
                    with suppress(Exception):
                        await self._get_httoken(
                            f"{self._base_url}/html/content/overview/index.html",
                            force_refresh=True,
                        )
                    return

                # Router issued a modern SHA256 challenge; never fall through to legacy MD5
                # (which would spam extra G104 failed logins and trigger router lockout).
                raise SpeedportAuthError("Invalid router password")
        except (SpeedportConnectionError, SpeedportAuthError):
            # Re-raise connection/auth errors immediately without falling back to MD5
            raise
        except Exception as exc:
            __LOGGER.debug(
                "Modern login attempt failed, falling back to legacy: %s", exc
            )

        # Fallback/Legacy: W 724V style (MD5)
        self._encrypted_mode = False
        login_page = f"{self._base_url}/html/login/index.html"
        token = await self._get_httoken(login_page)
        self._token = token
        password_hash = md5(self._password.encode("utf-8")).hexdigest()

        # Build form body manually to ensure compatibility
        data = {"password": password_hash, "showpw": "0", "_tn": token}

        kwargs = self._req_kwargs()
        headers = dict(kwargs.get("headers", {}))
        headers.update(
            {"Referer": login_page, "Content-Type": "application/x-www-form-urlencoded"}
        )

        # We try multiple combinations for legacy models:
        methods = [
            {"password": password_hash, "showpw": "0", "_tn": token},
            {"password": password_hash, "showpw": "0", "httoken": token},
            {"password": self._password, "showpw": "0", "httoken": token},
        ]

        for body in methods:
            try:
                req_kwargs = {k: v for k, v in kwargs.items() if k != "headers"}
                req_kwargs.setdefault("timeout", aiohttp.ClientTimeout(total=15))
                async with self._session.post(
                    f"{self._base_url}/data/Login.json",
                    data=body,
                    headers=headers,
                    **req_kwargs,
                ) as resp:
                    text = await resp.text(errors="replace")
                    result = _parse_response(text)
                    login_status = str(
                        result.get("login", result.get("status", ""))
                    ).lower()
                    if login_status in ("success", "ok", "true", "1"):
                        # Navigate to overview to "activate" the session
                        nav_headers = dict(kwargs.get("headers", {}))
                        nav_headers["Referer"] = login_page
                        nav_kwargs = {k: v for k, v in kwargs.items() if k != "headers"}
                        nav_kwargs.setdefault(
                            "timeout", aiohttp.ClientTimeout(total=15)
                        )
                        async with self._session.get(
                            f"{self._base_url}/html/content/overview/index.html?lang=de",
                            headers=nav_headers,
                            **nav_kwargs,
                        ):
                            pass
                        self._logged_in = True
                        _LOGGER.info(
                            "Successfully logged in (Legacy mode) to %s", self._host
                        )
                        return
            except aiohttp.ClientError as exc:
                # If we get a connection error, do not loop over other bodies
                raise SpeedportConnectionError(f"Login request failed: {exc}") from exc
            except Exception as exc:
                __LOGGER.debug("Login method failed: %s", exc)

        raise SpeedportAuthError("All login methods failed")
