"""Outbound HTTP for user-supplied URLs, hardened against SSRF.

The URL comes from the user, so every request (including every redirect hop):

* must be ``http``/``https`` on the default port, without credentials;
* must resolve **only** to globally routable addresses: loopback, private, link-local
  (cloud metadata), CGNAT, multicast and reserved ranges are refused;
* is sent to the exact IP that was checked, so a second DNS answer cannot redirect it
  (DNS rebinding). For HTTPS, SNI and certificate verification still use the real
  hostname;
* has a short timeout and a response-size cap, and only follows a few redirects.

``robots.txt`` is honoured: a site that disallows our user agent is not read.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.integrations.base import PermanentAdapterError, TransientAdapterError

Resolver = Callable[[str, int], list[str]]

BOT_TOKEN = "ProfileFinderBot"  # noqa: S105 — robots.txt user-agent token, not a secret
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa", ".corp")
_REDIRECTS = {301, 302, 303, 307, 308}


class UnsafeURLError(PermanentAdapterError):
    code = "unsafe_url"


def default_resolver(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise PermanentAdapterError(f"The address {host} could not be found", code="dns_failed") from exc
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


@dataclass(frozen=True)
class FetchResult:
    url: str
    status_code: int
    content_type: str
    text: str
    truncated: bool


class SafeFetcher:
    def __init__(
        self,
        *,
        user_agent: str,
        timeout: float = 10.0,
        max_bytes: int = 1_000_000,
        max_redirects: int = 3,
        resolver: Resolver = default_resolver,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.max_bytes = max_bytes
        self.max_redirects = max_redirects
        self._resolver = resolver
        self._client = httpx.Client(
            transport=transport,
            timeout=httpx.Timeout(timeout),
            follow_redirects=False,
            # Connections are keyed by IP; never reuse one, so every request performs its own
            # TLS handshake and certificate check against its own hostname.
            limits=httpx.Limits(max_keepalive_connections=0),
            trust_env=False,  # never route user-controlled URLs through an environment proxy
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SafeFetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ------------------------------------------------------------------ validation
    def check_url(self, url: str, *, resolve: bool = True) -> tuple[httpx.URL, str | None]:
        """Validate ``url`` and return it together with the vetted IP to connect to.

        With ``resolve=False`` only the URL itself is checked (no DNS); used for fast
        feedback at submission time. The worker always re-checks with DNS before fetching."""
        if len(url) > 2048:
            raise UnsafeURLError("That address is too long")
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError as exc:
            raise UnsafeURLError("That address is not a valid URL") from exc
        scheme = parts.scheme.lower()
        if scheme not in ("http", "https"):
            raise UnsafeURLError("Only http and https addresses can be read")
        if parts.username or parts.password:
            raise UnsafeURLError("Addresses with embedded credentials are not allowed")
        host = (parts.hostname or "").rstrip(".").lower()
        if not host:
            raise UnsafeURLError("That address has no host name")
        if port not in (None, 80, 443):
            raise UnsafeURLError("Only the standard web ports (80 and 443) are allowed")
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if literal is None and (host == "localhost" or host.endswith(_BLOCKED_SUFFIXES) or "." not in host):
            raise UnsafeURLError("That address points to a private network")
        if literal is None and not resolve:
            return httpx.URL(url), None
        addresses = [str(literal)] if literal else self._resolver(host, port or (443 if scheme == "https" else 80))
        if not addresses:
            raise PermanentAdapterError(f"The address {host} could not be found", code="dns_failed")
        for address in addresses:
            if not _is_public(ipaddress.ip_address(address)):
                raise UnsafeURLError("That address points to a private or reserved network")
        return httpx.URL(url), addresses[0]

    # ------------------------------------------------------------------ requests
    def _send(self, url: httpx.URL, ip: str, accept: str) -> httpx.Response:
        host = url.host
        headers = {
            "Host": host if url.port is None else f"{host}:{url.port}",
            "User-Agent": self.user_agent,
            "Accept": accept,
            "Accept-Encoding": "identity",
        }
        extensions = {"sni_hostname": host} if url.scheme == "https" else {}
        request = self._client.build_request("GET", url.copy_with(host=ip), headers=headers, extensions=extensions)
        try:
            return self._client.send(request, stream=True)
        except httpx.TimeoutException as exc:
            raise TransientAdapterError(f"{host} took too long to respond", code="timeout") from exc
        except httpx.TransportError as exc:
            raise TransientAdapterError(f"Could not connect to {host}", code="connect_failed") from exc

    def get(self, url: str, *, accept: str = "text/html,application/xhtml+xml") -> FetchResult:
        current = url
        for _ in range(self.max_redirects + 1):
            checked, ip = self.check_url(current)
            if ip is None:  # unreachable: resolve=True always yields an address
                raise UnsafeURLError("That address could not be checked")
            response = self._send(checked, ip, accept)
            try:
                if response.status_code in _REDIRECTS and response.headers.get("location"):
                    current = urljoin(current, response.headers["location"])
                    continue
                body, truncated = self._read_capped(response)
                encoding = response.charset_encoding or "utf-8"
                return FetchResult(
                    url=current,
                    status_code=response.status_code,
                    content_type=response.headers.get("content-type", "").split(";")[0].strip().lower(),
                    text=body.decode(encoding, errors="replace"),
                    truncated=truncated,
                )
            finally:
                response.close()
        raise PermanentAdapterError("The site redirected too many times", code="too_many_redirects")

    def _read_capped(self, response: httpx.Response) -> tuple[bytes, bool]:
        chunks: list[bytes] = []
        size = 0
        try:
            for chunk in response.iter_bytes():
                chunks.append(chunk)
                size += len(chunk)
                if size >= self.max_bytes:
                    return b"".join(chunks)[: self.max_bytes], True
        except httpx.TimeoutException as exc:
            raise TransientAdapterError("The site took too long to respond", code="timeout") from exc
        except httpx.TransportError as exc:
            raise TransientAdapterError("The connection was interrupted", code="connect_failed") from exc
        return b"".join(chunks), False

    # ------------------------------------------------------------------ robots.txt
    def allowed_by_robots(self, url: str) -> bool:
        """RFC 9309: a missing robots.txt (4xx) allows everything; an unreachable one (5xx,
        network error) is treated as a full disallow."""
        parts = urlsplit(url)
        robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        try:
            result = self.get(robots_url, accept="text/plain")
        except TransientAdapterError:
            return False
        if 400 <= result.status_code < 500:
            return True
        if result.status_code >= 500:
            return False
        parser = RobotFileParser()
        parser.parse(result.text.splitlines())
        return parser.can_fetch(BOT_TOKEN, url)
