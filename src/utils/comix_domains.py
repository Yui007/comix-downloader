"""Supported Comix site domains."""

from __future__ import annotations

from urllib.parse import urlparse

COMIX_DOMAINS = ("comix.to", "comix.li", "comix.st", "comix.ws")
COMIX_BASE_URL = "https://comix.li"


def is_comix_host(host: str | None) -> bool:
    """Return True for a Comix site or one of its subdomains."""
    host = (host or "").lower()
    return any(host == domain or host.endswith("." + domain) for domain in COMIX_DOMAINS)


def is_comix_url(url: str | None) -> bool:
    if not isinstance(url, str) or not url:
        return False
    try:
        return is_comix_host(urlparse(url).hostname)
    except ValueError:
        return False


def comix_referer(url: str | None) -> str:
    """Return the site root serving this URL, defaulting to the primary site."""
    host = ""
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        pass
    for domain in COMIX_DOMAINS:
        if host == domain or host.endswith("." + domain):
            return f"https://{domain}/"
    return COMIX_BASE_URL + "/"
