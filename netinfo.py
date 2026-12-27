"""Adresa la care telefoanele din aceeași rețea pot deschide aplicația."""
from __future__ import annotations

import socket

from fastapi import Request

import config

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def lan_ip() -> str | None:
    # Un "connect" UDP nu trimite pachete; doar alege interfața de ieșire.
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
    """Mesaj pentru Game Master dacă adresa din QR nu poate fi deschisă de pe telefoane."""
    if config.PUBLIC_BASE_URL:
        return ""
    if request.url.hostname not in _LOCAL_HOSTS:
        return ""
    address = lan_ip()
    if not address:
        return "Calculatorul nu pare conectat la o rețea, deci telefoanele nu pot intra."
    port = request.url.port or 80
    try:
        with socket.create_connection((address, port), timeout=0.5):
            return ""
    except OSError:
        return (
            "Serverul ascultă doar pe acest calculator, deci telefoanele nu pot intra. "
            "Oprește-l și pornește-l cu: python main.py"
        )
