"""Telekom Speedport API client.

Supports multiple generations of Speedport routers:
- Older models (e.g. W 724V): Plain JSON, MD5 login, httoken CSRF.
- Newer models (e.g. Smart 3/4, Pro): AES-CCM encrypted JSON, SHA256 challenge-response login.
- Speedport Pro Plus: Sagemcom XMO API with SHA512 challenge-response login.
"""

from __future__ import annotations

import asyncio  # noqa: F401
import json
import logging
import re
import time  # noqa: F401
from typing import Any, cast

import aiohttp
from Crypto.Cipher import AES
from yarl import URL

from .models import SpeedportAuthError as SpeedportAuthError
from .models import SpeedportConnectionError as SpeedportConnectionError
from .models import SpeedportData as SpeedportData
from .models import WlanDevice as WlanDevice
from .xmo import (
    SagemcomXmoClient,
)

_LOGGER = logging.getLogger(__name__)

# The default key used for initial/public encrypted communication on newer models
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


def _simplify_response(data: list[dict[str, Any]]) -> dict[str, Any]:
    """Convert the Speedport API's list-of-dicts format into a flat dict.

    This version is robust for legacy models (W 724V) where properties are often
    nested in lists of varid/varvalue pairs.
    """
    result: dict[str, Any] = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        varid = item.get("varid", "")
        varvalue = item.get("varvalue", "")

        if isinstance(varvalue, list):
            # Check if this list is a collection of property dicts (varid/varvalue pairs)
            if varvalue and all(isinstance(v, dict) and "varid" in v for v in varvalue):
                flat_item = {}
                for v in varvalue:
                    v_id = v.get("varid", "")
                    v_val = v.get("varvalue", "")
                    if isinstance(v_val, list):
                        # Nested properties? Flatten them too
                        v_val = _simplify_response(v_val)
                    flat_item[v_id] = v_val

                # If we already have a list for this varid, append. Otherwise create list.
                if varid in result and isinstance(result[varid], list):
                    result[varid].append(flat_item)
                else:
                    result[varid] = [flat_item]
            else:
                # Fallback: process list normally
                sub_items = []
                for sub in varvalue:
                    if isinstance(sub, dict) and "varid" in sub:
                        sub_items.append(_simplify_response([sub]))
                    else:
                        sub_items.append(sub)
                result[varid] = sub_items
        else:
            result[varid] = varvalue
    return result


def _decode(data: str, key: str = DEFAULT_KEY) -> dict[str, Any] | str:
    """Decode Speedport's AES-CCM encrypted response."""
    try:
        ciphertext_tag = bytes.fromhex(data)
        cipher = AES.new(bytes.fromhex(key), AES.MODE_CCM, bytes.fromhex(key)[:8])
        decrypted = cipher.decrypt_and_verify(
            ciphertext_tag[:-16], ciphertext_tag[-16:]
        )
        text = decrypted.decode("utf-8")
        try:
            parsed = cast(dict[str, Any] | list[Any], json.loads(text))
            if isinstance(parsed, list):
                return _simplify_response(parsed)
            return parsed
        except json.JSONDecodeError:
            return text
    except Exception as exc:
        _LOGGER.debug("Failed to decode encrypted data: %s", exc)
        return data


def _encode(data: str, key: str = DEFAULT_KEY) -> str:
    """Encode data using Speedport's AES-CCM encryption."""
    cipher = AES.new(bytes.fromhex(key), AES.MODE_CCM, bytes.fromhex(key)[:8])
    ciphertext, tag = cipher.encrypt_and_digest(data.encode("utf-8"))
    return ciphertext.hex() + tag.hex()


def _parse_response(
    text: str, key: str | None = None, fallback_key: str | None = None
) -> dict[str, Any]:
    """Parse a response from the Speedport router (handles plain and encrypted)."""
    if not text or text.strip() in ("[]", ""):
        return {}

    # Check if it's hex (encrypted) or JSON (plain)
    cleaned_text = text.strip()
    if HEX_RE.match(cleaned_text) and len(cleaned_text) > 32:
        decoded = _decode(cleaned_text, key or DEFAULT_KEY)
        if isinstance(decoded, dict):
            return decoded
        if fallback_key and fallback_key != (key or DEFAULT_KEY):
            fallback_decoded = _decode(cleaned_text, fallback_key)
            if isinstance(fallback_decoded, dict):
                return fallback_decoded
        return {}

    try:
        data = json.loads(text)
        if isinstance(data, list):
            return _simplify_response(data)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError as exc:
        _LOGGER.debug("Failed to parse JSON response: %s", exc)
    return {}


from .api_part1 import _SpeedportClientPart1Mixin  # noqa: E402
from .api_part2 import _SpeedportClientPart2Mixin  # noqa: E402
from .api_part3 import _SpeedportClientPart3Mixin  # noqa: E402
from .api_part4 import _SpeedportClientPart4Mixin  # noqa: E402
from .api_part5 import _SpeedportClientPart5Mixin  # noqa: E402


class SpeedportClient(
    _SpeedportClientPart1Mixin,
    _SpeedportClientPart2Mixin,
    _SpeedportClientPart3Mixin,
    _SpeedportClientPart4Mixin,
    _SpeedportClientPart5Mixin,
):
    """API client for Telekom Speedport routers.

    Supports legacy (plain), modern (encrypted), and Sagemcom XMO models.
    """

    def __init__(
        self,
        host: str,
        password: str,
        session: aiohttp.ClientSession,
        use_https: bool = False,
    ) -> None:
        """Initialize the client."""
        host = host.strip()
        if host.startswith(("http://", "https://")):
            url = URL(host)
            self._host = url.host or host
            use_https = use_https or (url.scheme == "https")
        else:
            self._host = host.rstrip("/")

        self._password = password
        self._use_https = use_https
        self._session = session
        if (
            hasattr(self._session, "cookie_jar")
            and self._session.cookie_jar is not None
        ):
            # Allow cookies when host is configured with an IP address (default aiohttp behavior
            # drops cookies for IP addresses unless unsafe=True).
            try:
                self._session.cookie_jar._unsafe = True  # type: ignore[attr-defined]
            except Exception as err:
                _LOGGER.debug("Cookie jar unsafe flag not set: %s", err)
        self._base_url = (
            f"https://{self._host}" if use_https else f"http://{self._host}"
        )
        self._logged_in = False
        self._xmo_api_detected: bool | None = None
        self._sagemcom_client: SagemcomXmoClient | None = None
        self._login_key: str | None = None  # Challenge key for modern models
        self._encrypted_mode: bool | None = None  # Detected on first request
        self._token: str | None = None  # httoken / _tn for legacy models
        self._cached_httokens: dict[
            str, str
        ] = {}  # Cached CSRF tokens per page URL (modern) to avoid redundant HTML page loads
        # ToTR64 / CWMP Byte counter & bandwidth state
        self._totr64_enabled: bool = True
        self._totr64_backoff_until: float = 0.0
        self._totr64_interface_idx: int | None = None
        self._prev_bytes_received: int | None = None
        self._prev_bytes_sent: int | None = None
        self._prev_bytes_time: float | None = None

    # Action methods
