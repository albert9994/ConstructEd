"""The address phones on the same network can use to open the app."""
from __future__ import annotations

import socket

from fastapi import Request

import config

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def lan_ip() -> str | None:
    # A UDP "connect" sends nothing; it only picks the outgoing interface.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            address = probe.getsockname()[0]
        except OSError:
            return None
    return None if address.startswith("127.") else address


def public_base_url(request: Request) -> str:
    if config.PUBLIC_BASE_URL:
        return config.PUBLIC_BASE_URL
    base = str(request.base_url).rstrip("/")
    if request.url.hostname in _LOCAL_HOSTS:
        address = lan_ip()
        if address:
            port = f":{request.url.port}" if request.url.port else ""
            return f"{request.url.scheme}://{address}{port}"
    return base


def phone_access_warning(request: Request) -> str:
    """Warning for the facilitator when the QR address cannot be opened from phones."""
    if config.PUBLIC_BASE_URL:
        return ""
    if request.url.hostname not in _LOCAL_HOSTS:
        return ""
    address = lan_ip()
    if not address:
        return "This computer does not seem to be on a network, so phones cannot join."
    port = request.url.port or 80
    try:
        with socket.create_connection((address, port), timeout=0.5):
            return ""
    except OSError:
        return (
            "The server only listens on this computer, so phones cannot join. "
            "Stop it and start it again with: python main.py"
        )
