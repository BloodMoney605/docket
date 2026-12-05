"""Cliente HTTP con protección SSRF, DNS pinning, límites y reintentos.

Todas las peticiones salientes de los módulos pasan por aquí. La resolución
DNS se hace una vez y se fija la IP conectada, de modo que un cambio de DNS
entre la validación y la conexión (DNS rebinding) no redirija la petición a
una red interna.
"""

from __future__ import annotations

import gzip
import http.client
import io
import ipaddress
import json
import random
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from typing import Callable, Iterable

from ..core.branding import USER_AGENT
from ..core.config import Settings
from ..core.errors import CancelledError, SecurityError, UpstreamError
from .validators import is_ip, normalize_ip, normalize_url

REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD"})

_BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata",
    "metadata.google.internal",
    "metadata.google.internal.",
    "instance-data",
    "instance-data.ec2.internal",
}
_BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".home.arpa")
_METADATA_IPS = {
    "169.254.169.254",
    "fd00:ec2::254",
    "100.100.100.200",
    "192.0.0.192",
}


def is_public_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if str(address) in _METADATA_IPS:
        return False
    if (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
        or not address.is_global
    ):
        return False
    if address.version == 4:
        for network in (
            "0.0.0.0/8",
            "100.64.0.0/10",
            "192.0.0.0/24",
            "198.18.0.0/15",
            "240.0.0.0/4",
        ):
            if address in ipaddress.ip_network(network):
                return False
    else:
        for network in ("fc00::/7", "fe80::/10", "ff00::/8", "2001:db8::/32"):
            if address in ipaddress.ip_network(network):
                return False
    return True


def _doh_resolve(host: str) -> list[str]:
    """Fallback cuando el resolver del sistema falla.

    Consulta Cloudflare DoH con un endpoint fijo. No usa SafeHTTPClient para
    evitar una recursión de resolución.
    """
    ips: list[str] = []
    for rtype in ("A", "AAAA"):
        url = "https://cloudflare-dns.com/dns-query?" + urllib.parse.urlencode(
            {"name": host, "type": rtype}
        )
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/dns-json",
                "User-Agent": "OSINT-Resolver/0.1",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                raw = response.read(1_000_000)
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except (OSError, ValueError, urllib.error.URLError):
            continue
        for answer in data.get("Answer") or []:
            value = str(answer.get("data") or "").strip()
            if not value:
                continue
            try:
                candidate = normalize_ip(value)
            except Exception:  # noqa: BLE001
                continue
            if candidate not in ips:
                ips.append(candidate)
        if ips:
            break
    return ips


def _resolve(host: str, port: int, allow_private: bool) -> list[str]:
    if is_ip(host):
        ip = normalize_ip(host)
        if not allow_private and not is_public_ip(ip):
            raise SecurityError("La dirección IP no es pública.")
        return [ip]

    lowered = host.lower().rstrip(".")
    if not allow_private:
        if lowered in _BLOCKED_HOSTNAMES or lowered.endswith(_BLOCKED_SUFFIXES):
            raise SecurityError("El host apunta a un nombre reservado o interno.")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        infos = []

    ips: list[str] = []
    for info in infos:
        candidate = str(info[4][0]).split("%", 1)[0]
        try:
            candidate = normalize_ip(candidate)
        except Exception:
            continue
        if candidate not in ips:
            ips.append(candidate)
    if not ips:
        ips = _doh_resolve(host)
    if not ips:
        raise UpstreamError(f"No se pudo resolver el host {host}.")

    if not allow_private:
        blocked = [ip for ip in ips if not is_public_ip(ip)]
        if blocked:
            raise SecurityError(
                "El host resuelve total o parcialmente a direcciones no públicas.",
                details={"host": host},
            )
    return ips


def resolve_public_ips(host: str, port: int, allow_private: bool = False) -> list[str]:
    return _resolve(host, port, allow_private)


@dataclass(frozen=True)
class PreparedRequest:
    url: str
    scheme: str
    host: str
    port: int
    path: str
    ips: tuple[str, ...]


def validate_fetch_url(url: str, allow_private: bool = False) -> PreparedRequest:
    normalized = normalize_url(url)
    parsed = urllib.parse.urlsplit(normalized)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise SecurityError("Solo se permiten peticiones HTTP y HTTPS.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise SecurityError("La URL no tiene host.")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise SecurityError("Host inválido.") from exc
    port = parsed.port or (443 if scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    ips = tuple(_resolve(host, port, allow_private))
    return PreparedRequest(
        url=normalized,
        scheme=scheme,
        host=host,
        port=port,
        path=path,
        ips=ips,
    )


@dataclass
class HttpResponse:
    url: str
    final_url: str
    status: int
    reason: str
    headers: dict[str, list[str]] = field(default_factory=dict)
    body: bytes = b""
    redirects: list[dict] = field(default_factory=list)
    elapsed_ms: int = 0
    truncated: bool = False

    @property
    def text(self) -> str:
        charset = "utf-8"
        content_type = self.header("content-type")
        if "charset=" in content_type.lower():
            charset = content_type.lower().split("charset=", 1)[1].split(";")[0].strip()
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)

    def header(self, name: str, default: str = "") -> str:
        values = self.headers.get(name.lower())
        return ", ".join(values) if values else default


class HostRateLimiter:
    """Separación mínima entre peticiones al mismo host."""

    def __init__(
        self,
        rate_per_second: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.interval = 1.0 / rate_per_second if rate_per_second > 0 else 0.0
        self._clock = clock
        self._sleep = sleep
        self._next: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str, cancel: threading.Event | None = None) -> None:
        if self.interval <= 0:
            return
        with self._lock:
            now = self._clock()
            target = max(now, self._next.get(host, now))
            self._next[host] = target + self.interval
        while True:
            if cancel is not None and cancel.is_set():
                raise CancelledError("Petición cancelada.")
            remaining = target - self._clock()
            if remaining <= 0:
                return
            self._sleep(min(remaining, 0.1))


class _PinnedConnectionMixin:
    _pinned_ip: str

    def _create_pinned_connection(self, address, timeout, source_address):  # noqa: ANN001
        return socket.create_connection(
            (self._pinned_ip, self.port), timeout, source_address
        )


class _PinnedHTTPConnection(_PinnedConnectionMixin, http.client.HTTPConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._pinned_ip = ip
        self._create_connection = self._create_pinned_connection


class _PinnedHTTPSConnection(_PinnedConnectionMixin, http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: float, context: ssl.SSLContext) -> None:
        super().__init__(host, port, timeout=timeout, context=context)
        self._pinned_ip = ip
        self._create_connection = self._create_pinned_connection


def _decode_body(raw: bytes, encoding: str, limit: int) -> tuple[bytes, bool]:
    encoding = (encoding or "").lower()
    data = raw
    used = False
    try:
        if "gzip" in encoding:
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
                data = handle.read(limit + 1)
            used = True
        elif "deflate" in encoding:
            decoder = zlib.decompressobj()
            data = decoder.decompress(raw, limit + 1)
            used = True
    except (OSError, EOFError, zlib.error):
        data = raw
        used = False
    truncated = len(data) > limit or (used and len(raw) > limit)
    return data[:limit], truncated


def _header_dict(headers: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key, value in headers:
        out.setdefault(str(key).lower(), []).append(str(value))
    return out


def _retry_after(response: HttpResponse) -> float | None:
    raw = response.header("retry-after").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        try:
            moment = parsedate_to_datetime(raw)
            value = moment.timestamp() - time.time()
        except (TypeError, ValueError, OverflowError):
            return None
    return max(0.0, min(value, 10.0))


class SafeHTTPClient:
    def __init__(
        self,
        settings: Settings,
        *,
        allow_private: bool = False,
        resolver: Callable[[str, int, bool], list[str]] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.allow_private = allow_private
        self._resolver = resolver or resolve_public_ips
        self._sleep = sleep
        self.limiter = HostRateLimiter(settings.rate_limit_per_second, sleep=sleep)

    # API
    def fetch(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: bytes | str | None = None,
        timeout: float | None = None,
        max_bytes: int | None = None,
        allow_redirects: bool | None = None,
        verify_tls: bool = True,
        retries: int | None = None,
        cancel: threading.Event | None = None,
    ) -> HttpResponse:
        method = method.upper()
        timeout = float(timeout if timeout is not None else self.settings.http_timeout)
        max_bytes = int(max_bytes if max_bytes is not None else self.settings.max_response_bytes)
        allow_redirects = True if allow_redirects is None else allow_redirects
        retries = self.settings.retries if retries is None else retries
        if isinstance(body, str):
            body = body.encode("utf-8")

        current = normalize_url(url)
        current_headers = dict(headers or {})
        redirects: list[dict] = []
        started = time.perf_counter()

        for hop in range(self.settings.max_redirects + 1):
            self._check_cancel(cancel)
            prepared = validate_fetch_url(current, allow_private=self.allow_private)
            self.limiter.wait(prepared.host, cancel)
            response = self._request_with_retries(
                prepared,
                method=method,
                headers=current_headers,
                body=body,
                timeout=timeout,
                max_bytes=max_bytes,
                verify_tls=verify_tls,
                retries=retries,
                cancel=cancel,
            )
            response.url = current
            response.final_url = current
            response.redirects = redirects

            location = response.header("location")
            if not allow_redirects or response.status not in REDIRECT_STATUSES or not location:
                response.elapsed_ms = int((time.perf_counter() - started) * 1000)
                return response

            if len(redirects) >= self.settings.max_redirects:
                raise UpstreamError("Se superó el máximo de redirecciones permitidas.")

            next_url = urllib.parse.urljoin(current, location)
            next_prepared = validate_fetch_url(next_url, allow_private=self.allow_private)
            redirects.append(
                {"status": response.status, "from": current, "to": next_prepared.url}
            )

            if prepared.host != next_prepared.host:
                for sensitive in ("authorization", "cookie", "proxy-authorization"):
                    current_headers = {
                        key: value
                        for key, value in current_headers.items()
                        if key.lower() != sensitive
                    }
            if response.status == 303 or (
                response.status in (301, 302) and method not in IDEMPOTENT_METHODS
            ):
                method = "GET"
                body = None
            current = next_prepared.url

        raise UpstreamError("Se superó el máximo de redirecciones permitidas.")

    def get_json(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        cancel: threading.Event | None = None,
        retries: int | None = None,
    ) -> tuple[object, HttpResponse]:
        request_headers = {"Accept": "application/json"}
        if headers:
            request_headers.update(headers)
        response = self.fetch(
            url,
            headers=request_headers,
            timeout=timeout,
            cancel=cancel,
            retries=retries,
        )
        if not response.body:
            raise UpstreamError(
                "La respuesta está vacía.", details={"status": response.status}
            )
        try:
            return response.json(), response
        except (ValueError, json.JSONDecodeError) as exc:
            raise UpstreamError(
                "La respuesta no es JSON válido.", details={"status": response.status}
            ) from exc

    # internal
    @staticmethod
    def _check_cancel(cancel: threading.Event | None) -> None:
        if cancel is not None and cancel.is_set():
            raise CancelledError("Petición cancelada.")

    def _request_with_retries(
        self,
        prepared: PreparedRequest,
        *,
        method: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
        verify_tls: bool,
        retries: int,
        cancel: threading.Event | None,
    ) -> HttpResponse:
        attempts = retries + 1 if method in IDEMPOTENT_METHODS else 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            self._check_cancel(cancel)
            try:
                response = self._request_once(
                    prepared,
                    method=method,
                    headers=headers,
                    body=body,
                    timeout=timeout,
                    max_bytes=max_bytes,
                    verify_tls=verify_tls,
                    cancel=cancel,
                )
            except (SecurityError, CancelledError):
                raise
            except UpstreamError as exc:
                last_error = exc
                if attempt + 1 < attempts:
                    self._backoff(attempt, None, cancel)
                    continue
                raise
            if response.status in RETRY_STATUSES and attempt + 1 < attempts:
                self._backoff(attempt, _retry_after(response), cancel)
                continue
            return response
        if last_error:
            raise last_error
        raise UpstreamError("La petición falló sin respuesta.")

    def _request_once(
        self,
        prepared: PreparedRequest,
        *,
        method: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
        verify_tls: bool,
        cancel: threading.Event | None,
    ) -> HttpResponse:
        request_headers = {
            "User-Agent": self.settings.user_agent or USER_AGENT,
            "Accept": "*/*",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "close",
        }
        request_headers.update({str(key): str(value) for key, value in headers.items()})

        path = urllib.parse.quote(prepared.path, safe="/%:@!$&'()*+,;=-._~?=")
        last_error = "sin conexión"
        for ip in prepared.ips:
            self._check_cancel(cancel)
            connection = None
            try:
                if prepared.scheme == "https":
                    context = ssl.create_default_context()
                    if not verify_tls:
                        context.check_hostname = False
                        context.verify_mode = ssl.CERT_NONE
                    connection = _PinnedHTTPSConnection(
                        prepared.host, prepared.port, ip, timeout, context
                    )
                else:
                    connection = _PinnedHTTPConnection(
                        prepared.host, prepared.port, ip, timeout
                    )
                connection.request(method, path, body=body, headers=request_headers)
                raw_response = connection.getresponse()
                raw = raw_response.read(max_bytes + 1)
                truncated = len(raw) > max_bytes
                body_bytes, decoded_truncated = _decode_body(
                    raw[:max_bytes], raw_response.headers.get("Content-Encoding", ""), max_bytes
                )
                return HttpResponse(
                    url=prepared.url,
                    final_url=prepared.url,
                    status=int(raw_response.status),
                    reason=str(raw_response.reason),
                    headers=_header_dict(raw_response.getheaders()),
                    body=body_bytes,
                    truncated=truncated or decoded_truncated,
                )
            except CancelledError:
                raise
            except (socket.timeout, TimeoutError):
                last_error = "tiempo de espera agotado"
            except ssl.SSLError as exc:
                last_error = f"error TLS: {exc.reason or exc}"
            except (OSError, Exception) as exc:  # http.client.HTTPException incluido
                last_error = f"{type(exc).__name__}: {exc}"
            finally:
                if connection is not None:
                    try:
                        connection.close()
                    except Exception:
                        pass
        raise UpstreamError(
            f"No se pudo conectar con {prepared.host}:{prepared.port} ({last_error})."
        )

    def _backoff(
        self,
        attempt: int,
        retry_after: float | None,
        cancel: threading.Event | None,
    ) -> None:
        delay = min(0.5 * (2 ** attempt) + random.uniform(0.0, 0.25), 8.0)
        if retry_after is not None:
            delay = max(delay, retry_after)
        deadline = time.monotonic() + delay
        while True:
            if cancel is not None and cancel.is_set():
                raise CancelledError("Petición cancelada.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            self._sleep(min(remaining, 0.1))
