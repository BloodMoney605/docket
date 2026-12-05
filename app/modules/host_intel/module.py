"""Host Intelligence pasiva: DNS, PTR, ASN, RDAP, Shodan InternetDB y HTTP.

No escanea puertos: los puertos y CVEs provienen de datos ya publicados por
Shodan InternetDB. La petición HTTP es una consulta normal al sitio.
"""

from __future__ import annotations

import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ...core import doh
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from ..ip_intel.module import _inspect as _inspect_ip, _is_ip, _is_private

MAX_BYTES = 300_000


def _title(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()[:220]


def _http(ctx: ModuleContext, target: str, is_ip: bool) -> dict:
    parsed = urllib.parse.urlsplit(target)
    if parsed.scheme in ("http", "https") and parsed.hostname:
        urls = [target]
        alternate = "http" if parsed.scheme == "https" else "https"
        urls.append(f"{alternate}://{parsed.netloc}/")
    else:
        schemes = ("http",) if is_ip else ("https", "http")
        urls = [f"{scheme}://{target}/" for scheme in schemes]
    last_error = ""
    for url in urls:
        try:
            response = ctx.client.fetch(
                url,
                timeout=ctx.request_timeout(8),
                cancel=ctx.cancel,
                max_bytes=MAX_BYTES,
                retries=0,
            )
        except CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            continue
        headers = {
            name: response.header(name)
            for name in (
                "server",
                "x-powered-by",
                "via",
                "cf-ray",
                "x-cache",
                "x-served-by",
                "x-azure-ref",
                "x-amz-cf-id",
                "x-fastly-request-id",
                "strict-transport-security",
                "content-security-policy",
                "x-frame-options",
                "x-content-type-options",
                "referrer-policy",
            )
        }
        hint_values = " ".join(
            headers.get(name, "")
            for name in ("cf-ray", "x-azure-ref", "x-amz-cf-id", "x-fastly-request-id", "x-served-by")
        ).lower()
        cdn = ""
        for marker, label in (
            ("cloudflare", "Cloudflare"),
            ("azure", "Azure"),
            ("cloudfront", "CloudFront"),
            ("fastly", "Fastly"),
            ("akamai", "Akamai"),
        ):
            if marker in hint_values:
                cdn = label
                break
        final_url = getattr(response, "final_url", "") or url
        return {
            "scheme": urllib.parse.urlsplit(final_url).scheme,
            "status": response.status,
            "final_url": final_url,
            "https": final_url.startswith("https://"),
            "title": _title(response.text),
            "server": headers.get("server", ""),
            "powered_by": headers.get("x-powered-by", ""),
            "cdn": cdn,
            "headers": {key: value for key, value in headers.items() if value},
            "security": {
                name: bool(headers.get(name))
                for name in (
                    "strict-transport-security",
                    "content-security-policy",
                    "x-frame-options",
                    "x-content-type-options",
                    "referrer-policy",
                )
            },
            "fetch_error": "",
        }
    return {
        "scheme": "",
        "status": None,
        "final_url": "",
        "https": False,
        "title": "",
        "server": "",
        "powered_by": "",
        "cdn": "",
        "headers": {},
        "security": {},
        "fetch_error": last_error,
    }


def _risk(ips: list[dict], http: dict) -> list[str]:
    risk: list[str] = []
    sensitive = {21, 23, 25, 135, 139, 445, 1433, 3306, 3389, 5432, 5900, 6379, 9200, 11211, 27017}
    for item in ips:
        ip = item.get("ip", "")
        if _is_private(ip):
            risk.append(f"{ip}: dirección privada o reservada.")
        shodan = item.get("shodan") or {}
        ports = [port for port in shodan.get("ports") or [] if isinstance(port, int)]
        bad_ports = sorted(set(ports) & sensitive)
        if bad_ports:
            risk.append(f"{ip}: puertos sensibles publicados por Shodan: {', '.join(map(str, bad_ports))}.")
        vulns = shodan.get("vulns") or []
        if vulns:
            risk.append(f"{ip}: {len(vulns)} CVEs conocidos en Shodan.")
        tags = {str(tag).lower() for tag in (shodan.get("tags") or [])}
        suspicious_tags = tags & {"vpn", "proxy", "tor", "malware", "compromised", "honeypot", "c2", "botnet", "eol"}
        if suspicious_tags:
            risk.append(f"{ip}: etiquetas sensibles de Shodan: {', '.join(sorted(suspicious_tags))}.")
    if http.get("status") and not http.get("https"):
        risk.append("El host responde por HTTP sin HTTPS en la primera respuesta.")
    security = http.get("security") or {}
    missing = [name for name, present in security.items() if not present]
    if missing:
        risk.append("Cabeceras de seguridad ausentes: " + ", ".join(sorted(missing)) + ".")
    if http.get("server"):
        risk.append(f"Servidor declarado: {http['server']}.")
    return risk


@register_module(
    name="host_intel",
    label="Host Intelligence",
    description=(
        "DNS, PTR, ASN/geolocalización, RDAP, puertos/CVEs pasivos de Shodan "
        "InternetDB y postura HTTP. No escanea puertos."
    ),
    target_types={"domain", "ip", "url"},
    timeout=75,
)
def run(ctx: ModuleContext) -> ModuleResult:
    errors: list[dict] = []
    warnings: list[str] = []
    resolved_from = ""
    target = ctx.target.value
    host = urllib.parse.urlsplit(target).hostname if ctx.target.type.value == "url" else target
    host = (host or "").strip().lower()
    if not host:
        return ModuleResult.failure(
            module="host_intel",
            target=target,
            target_type=ctx.target.type.value,
            code="invalid_url",
            message="La URL no tiene un host válido.",
        )
    if ctx.target.type.value == "ip" or _is_ip(host):
        ips = [host]
    else:
        resolved_from = host
        answers = [
            doh.query(ctx.client, host, "A", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
            doh.query(ctx.client, host, "AAAA", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
        ]
        ips = []
        for answer in answers:
            if answer.error:
                errors.append({"code": "dns_error", "message": answer.error})
            for record in answer.records:
                if record["value"] not in ips:
                    ips.append(record["value"])
        if not ips:
            return ModuleResult.failure(
                module="host_intel",
                target=target,
                target_type=ctx.target.type.value,
                code="no_addresses",
                message=f"El host {host} no resuelve a ninguna dirección.",
                errors=errors,
            )
        warnings.append(f"Direcciones obtenidas resolviendo {resolved_from}.")

    ips = ips[:3]
    with ThreadPoolExecutor(max_workers=min(3, len(ips)) or 1) as pool:
        ip_results = list(pool.map(lambda ip: _inspect_ip(ctx, ip), ips))

    sources: list[Source] = [
        Source(name="DNS-over-HTTPS", url="https://cloudflare-dns.com/dns-query"),
        Source(name="Shodan InternetDB", url="https://internetdb.shodan.io/"),
        Source(name="RDAP", url="https://rdap.org/"),
        Source(name="ip-api", url="https://ip-api.com/"),
    ]
    http_profile = _http(ctx, target, ctx.target.type.value == "ip")
    if http_profile.get("status") is not None:
        sources.append(Source(name="HTTP público", url=http_profile.get("final_url") or ""))
    if http_profile.get("fetch_error"):
        warnings.append(f"No se pudo consultar HTTP: {http_profile['fetch_error']}.")

    clean_ips = []
    for item in ip_results:
        item.pop("sources", None)
        clean_ips.append(item)
        if item.get("geo", {}).get("status") not in (None, "success", "unavailable"):
            warnings.append(f"Geolocalización parcial para {item.get('ip')}.")
    if len(ips) == 3:
        warnings.append("Se analizan como máximo 3 direcciones.")
    if any(_is_private(ip) for ip in ips):
        warnings.append("El objetivo incluye direcciones privadas o reservadas.")

    risk = _risk(clean_ips, http_profile)
    data = {
        "query": target,
        "resolved_from": resolved_from,
        "ips": clean_ips,
        "http": http_profile,
        "risk": risk,
        "passive": True,
        "notes": [
            "Los puertos y CVEs provienen de Shodan InternetDB; no se realiza escaneo activo.",
            "La consulta HTTP es una petición normal al sitio, no un escaneo de puertos.",
        ],
    }
    status = "partial" if errors else "ok"
    if status == "partial":
        return ModuleResult.partial(
            module="host_intel",
            target=target,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    return ModuleResult.ok(
        module="host_intel",
        target=target,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )
