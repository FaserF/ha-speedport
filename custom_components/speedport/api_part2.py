"""Extracted methods (part 2) for SpeedportClient."""

from __future__ import annotations

import logging
import re
import time
from typing import TYPE_CHECKING, Any

import aiohttp

_LOGGER = logging.getLogger(__name__)
DEFAULT_KEY = "cdc0cac1280b516e674f0057e4929bca84447cca8425007e33a88a5cf598a190"
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


class _SpeedportClientPart2Mixin:
    """Mixin part 2 for SpeedportClient."""

    if TYPE_CHECKING:
        _host: str
        _prev_bytes_received: int | None
        _prev_bytes_sent: int | None
        _prev_bytes_time: float | None
        _session: Any
        _totr64_backoff_until: float
        _totr64_enabled: bool
        _totr64_interface_idx: int | None

    async def _get_totr64_stats(self) -> dict[str, Any]:
        """Fetch byte counters from ToTR64 SOAP endpoint (Port 5438)."""
        now = time.time()
        if not self._totr64_enabled or now < self._totr64_backoff_until:
            return {}

        headers = {
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": "urn:telekom-de:device:TO_InternetGatewayDevice:2#GetParameterValues",
            "Connection": "close",
        }

        # Try cached interface index first, or default to 5 (BONDING/habond), fallback candidates
        candidate_indices: list[int] = []
        if self._totr64_interface_idx is not None:
            candidate_indices.append(self._totr64_interface_idx)
        for idx in (5, 1, 2, 3, 4, 6, 7, 8):
            if idx not in candidate_indices:
                candidate_indices.append(idx)

        url = f"http://{self._host}:5438/"

        for idx in candidate_indices:
            # We query the exact parameters that the CWMP schema expects for traffic counters.
            body = f"""<soap-env:Envelope
    xmlns:soap-env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:cwmp="urn:telekom-de.totr64-2-n">
  <soap-env:Body>
    <cwmp:GetParameterValues xmlns:cwmp="urn:dslforum-org:cwmp-1-0">
      <cwmp:ParameterNames length="2">
        <xsd:string>Device.IP.Interface.{idx}.Stats.BytesReceived</xsd:string>
        <xsd:string>Device.IP.Interface.{idx}.Stats.BytesSent</xsd:string>
      </cwmp:ParameterNames>
    </cwmp:GetParameterValues>
  </soap-env:Body>
</soap-env:Envelope>"""
            try:
                async with self._session.post(
                    url,
                    data=body,
                    headers=headers,
                    ssl=False,
                    timeout=aiohttp.ClientTimeout(total=1.5),
                ) as resp:
                    text = await resp.text(errors="replace")

                    if "9801" in text:
                        _LOGGER.debug(
                            "ToTR64 SOAP fault 9801 (session active), backing off for 60s"
                        )
                        self._totr64_backoff_until = now + 60.0
                        return {}

                    # Parse BytesReceived and BytesSent
                    rx_match = re.search(
                        r"BytesReceived</Name>\s*<Value[^>]*>(\d+)</Value>", text
                    )
                    if not rx_match:
                        rx_match = re.search(
                            r"Device\.IP\.Interface\.\d+\.Stats\.BytesReceived.*?(\d+)",
                            text,
                            re.DOTALL,
                        )

                    tx_match = re.search(
                        r"BytesSent</Name>\s*<Value[^>]*>(\d+)</Value>", text
                    )
                    if not tx_match:
                        tx_match = re.search(
                            r"Device\.IP\.Interface\.\d+\.Stats\.BytesSent.*?(\d+)",
                            text,
                            re.DOTALL,
                        )

                    if rx_match and tx_match:
                        rx_bytes = int(rx_match.group(1))
                        tx_bytes = int(tx_match.group(1))
                        self._totr64_interface_idx = idx

                        stats: dict[str, Any] = {
                            "bytes_received": rx_bytes,
                            "bytes_sent": tx_bytes,
                        }

                        # Check for IPv4 / IPv6 addresses in SOAP response
                        ipv4_match = re.search(
                            r"IPv4Address\.\d+\.IPAddress</Name>\s*<Value[^>]*>([0-9\.]+)</Value>",
                            text,
                        )
                        if ipv4_match and ipv4_match.group(1) not in ("0.0.0.0", ""):
                            stats["totr64_ipv4"] = ipv4_match.group(1)

                        ipv6_match = re.search(
                            r"IPv6Address\.\d+\.IPAddress</Name>\s*<Value[^>]*>([0-9a-fA-F:]+)</Value>",
                            text,
                        )
                        if ipv6_match and ipv6_match.group(1) not in ("::", ""):
                            stats["totr64_ipv6"] = ipv6_match.group(1)

                        # Check for DNS Server in SOAP response
                        dns_match = re.search(
                            r"DNSServer(?:s)?</Name>\s*<Value[^>]*>([0-9\., ]+)</Value>",
                            text,
                        )
                        if dns_match and dns_match.group(1).strip() not in (
                            "0.0.0.0",
                            "",
                        ):
                            # Take first DNS if comma-separated
                            stats["totr64_dns_v4"] = (
                                dns_match.group(1).split(",")[0].strip()
                            )

                        # Compute bandwidth rates if we have previous sample
                        if (
                            self._prev_bytes_received is not None
                            and self._prev_bytes_sent is not None
                            and self._prev_bytes_time is not None
                        ):
                            elapsed = now - self._prev_bytes_time

                            if elapsed > 0.5:
                                delta_rx = rx_bytes - self._prev_bytes_received
                                delta_tx = tx_bytes - self._prev_bytes_sent

                                # Check for counter reset / reboot (delta >= 0)
                                if delta_rx >= 0 and delta_tx >= 0:
                                    # Mbit/s = (bytes * 8) / (elapsed * 1_000_000)
                                    stats["bandwidth_download"] = round(
                                        (delta_rx * 8) / (elapsed * 1_000_000), 3
                                    )
                                    stats["bandwidth_upload"] = round(
                                        (delta_tx * 8) / (elapsed * 1_000_000), 3
                                    )

                        self._prev_bytes_received = rx_bytes
                        self._prev_bytes_sent = tx_bytes
                        self._prev_bytes_time = now
                        return stats

            except aiohttp.ClientConnectorError:
                # Port 5438 is closed / not supported on older models like W 724V
                _LOGGER.debug(
                    "ToTR64 port 5438 not available on %s, disabling", self._host
                )
                self._totr64_enabled = False
                return {}
            except (aiohttp.ClientError, TimeoutError, OSError) as exc:
                _LOGGER.debug(
                    "ToTR64 port 5438 not reachable on %s (%s), backing off for 5 min",
                    self._host,
                    exc,
                )
                self._totr64_backoff_until = now + 300.0
                return {}
            except Exception as exc:
                _LOGGER.debug("ToTR64 stats fetch failed for index %d: %s", idx, exc)

        return {}
