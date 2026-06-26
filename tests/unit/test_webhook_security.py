"""Unit tests for webhook URL SSRF protection."""

from __future__ import annotations

import pytest

from meeting_ai.services.ingestion.domain.security import validate_public_webhook_url


def test_valid_public_url_passes() -> None:
    from unittest.mock import patch

    # Patch getaddrinfo to return a known public IP so this test doesn't
    # require real DNS resolution in offline/CI environments.
    public_ip = "93.184.216.34"  # example.com
    with patch(
        "meeting_ai.services.ingestion.domain.security.socket.getaddrinfo",
        return_value=[("", 0, 0, "", (public_ip, 0))],
    ):
        url = validate_public_webhook_url("https://hooks.example.com/receive")
    assert url == "https://hooks.example.com/receive"


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/hook",
        "http://127.0.0.1/hook",
        "http://::1/hook",
        "http://10.0.0.1/hook",
        "http://192.168.1.100/hook",
        "http://172.16.0.5/hook",
    ],
)
def test_internal_addresses_are_rejected(url: str) -> None:
    with pytest.raises(ValueError):
        validate_public_webhook_url(url)


def test_non_http_scheme_is_rejected() -> None:
    with pytest.raises(ValueError, match="http or https"):
        validate_public_webhook_url("ftp://example.com/hook")


def test_missing_host_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_public_webhook_url("https:///path")
