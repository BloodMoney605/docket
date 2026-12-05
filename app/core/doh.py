"""Consultas DNS-over-HTTPS compartidas por los módulos."""

from __future__ import annotations

import re
import threading
import urllib.parse
from dataclasses import dataclass, field

from ..core.errors import CancelledError
from ..security.net import SafeHTTPClient

TYPE_IDS = {
    "A": 1,
    "AAAA": 28,
    "MX": 15,
    "NS": 2,
    "TXT": 16,
    "SOA": 6,
    "CNAME": 5,
    "CAA": 257,
    "PTR": 12,
}
PROVIDERS = (
    ("Cloudflare DoH", "https://cloudflare-dns.com/dns-query"),
    ("Google DoH", "https://dns.google/resolve"),
)


@dataclass
class DohAnswer:
    records: list[dict] = field(default_factory=list)
    status: int | None = None
    provider: str | None = None
    url: str | None = None
    error: str | None = None


def _clean_txt(value: str) -> str:
    parts = re.findall(r'"([^"]*)"', value)
    return "".join(parts) if parts else value


def query(
    client: SafeHTTPClient,
    name: str,
    rtype: str,
    *,
    timeout: float = 8.0,
    cancel: threading.Event | None = None,
    providers: tuple[tuple[str, str], ...] = PROVIDERS,
) -> DohAnswer:
    rtype = rtype.upper()
    last_error = ""
    for provider, base in providers:
        url = f"{base}?{urllib.parse.urlencode({'name': name, 'type': rtype})}"
        try:
            data, response = client.get_json(
                url,
                headers={"Accept": "application/dns-json"},
                timeout=timeout,
                cancel=cancel,
                retries=0,
            )
        except CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - se prueba el siguiente proveedor
            last_error = f"{provider}: {exc}"
            continue
        if response.status != 200:
            last_error = f"{provider}: HTTP {response.status}"
            continue
        if not isinstance(data, dict):
            last_error = f"{provider}: respuesta inválida"
            continue

        records: list[dict] = []
        for answer in data.get("Answer") or []:
            if not isinstance(answer, dict) or answer.get("type") != TYPE_IDS.get(rtype):
                continue
            value = str(answer.get("data", "")).strip()
            if rtype == "TXT":
                value = _clean_txt(value)
            if not value:
                continue
            ttl = answer.get("TTL")
            try:
                ttl = int(ttl) if ttl is not None else None
            except (TypeError, ValueError):
                ttl = None
            records.append({"value": value, "ttl": ttl})
        return DohAnswer(
            records=records,
            status=data.get("Status"),
            provider=provider,
            url=url,
        )
    return DohAnswer(error=last_error or "sin respuesta DNS")


def query_many(
    client: SafeHTTPClient,
    name: str,
    types: list[str],
    *,
    timeout: float = 8.0,
    cancel: threading.Event | None = None,
) -> dict[str, DohAnswer]:
    from concurrent.futures import ThreadPoolExecutor

    answers: dict[str, DohAnswer] = {}
    with ThreadPoolExecutor(max_workers=min(6, len(types) or 1)) as pool:
        futures = {
            rtype: pool.submit(query, client, name, rtype, timeout=timeout, cancel=cancel)
            for rtype in types
        }
        for rtype, future in futures.items():
            try:
                answers[rtype] = future.result()
            except CancelledError:
                for pending in futures.values():
                    pending.cancel()
                raise
            except Exception as exc:  # noqa: BLE001
                answers[rtype] = DohAnswer(error=str(exc))
    return answers


def reverse_name(ip: str) -> str:
    import ipaddress

    return ipaddress.ip_address(ip).reverse_pointer
