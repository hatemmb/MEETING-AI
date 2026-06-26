from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


def validate_public_webhook_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("webhook_url must use http or https")

    host = parsed.hostname
    if not host:
        raise ValueError("webhook_url host is required")

    _reject_internal_host(host)
    return url


def _reject_internal_host(host: str) -> None:
    if host.lower() in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("webhook_url host resolves to an internal address")

    try:
        _reject_internal_ip(ipaddress.ip_address(host))
        return
    except ValueError:
        pass

    try:
        addresses = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError("webhook_url host could not be resolved") from exc

    for addr in addresses:
        ip_text = addr[4][0]
        try:
            _reject_internal_ip(ipaddress.ip_address(ip_text))
        except ValueError as exc:
            raise ValueError("webhook_url host resolves to an internal address") from exc


def _reject_internal_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    if (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    ):
        raise ValueError("internal address is not allowed")
