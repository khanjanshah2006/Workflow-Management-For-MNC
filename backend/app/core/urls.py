"""Checks for links that users paste in (deliverable and submission URLs).

A stored link is later opened by a reviewer or a client, so it must not be a
``javascript:`` or ``data:`` URL (stored XSS) or point at an internal address
such as the cloud metadata service (SSRF) (E-11).
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

MAX_URL_LENGTH = 2000

_BLOCKED_HOSTS = {"localhost", "metadata", "metadata.google.internal"}
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".localdomain")


class UnsafeUrlError(ValueError):
    pass


def _is_internal_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Hosts like "0x7f.1" or "2130706433" are other spellings of 127.0.0.1.
        try:
            ip = ipaddress.ip_address(int(host, 0))
        except ValueError:
            return False
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def validate_public_url(url: str) -> str:
    """Return the trimmed URL if it is a public http(s) link, else raise UnsafeUrlError."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise UnsafeUrlError("The link is empty.")
    if len(cleaned) > MAX_URL_LENGTH:
        raise UnsafeUrlError(f"The link is longer than {MAX_URL_LENGTH} characters.")
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise UnsafeUrlError("The link can't contain spaces or control characters.")
    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in ("http", "https"):
        raise UnsafeUrlError("Only http:// and https:// links are allowed.")
    host = (parts.hostname or "").strip(".").lower()
    if not host:
        raise UnsafeUrlError("The link has no host name.")
    if parts.username or parts.password:
        raise UnsafeUrlError("Links with a user name or password aren't allowed.")
    if host in _BLOCKED_HOSTS or host.endswith(_BLOCKED_SUFFIXES) or "." not in host and ":" not in host and not host.isdigit():
        raise UnsafeUrlError("Links to internal addresses aren't allowed.")
    if _is_internal_ip(host):
        raise UnsafeUrlError("Links to internal addresses aren't allowed.")
    return cleaned
