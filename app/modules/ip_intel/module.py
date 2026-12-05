"""Inteligencia de IP con fuentes públicas y Shodan InternetDB."""

from __future__ import annotations

import ipaddress
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ...core import doh
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _is_private(ip: str) -> bool:
    try:
        address = ipaddress.ip_address(ip)
        return address.is_private or address.is_loopback or address.is_link_local
    except ValueError:
        return False


def _geo(ctx: ModuleContext, ip: str) -> dict:
    fields = (
        "status,message,country,countryCode,regionName,city,zip,lat,lon,timezone,"
        "isp,org,as,asname,reverse,query,hosting,proxy"
    )
    try:
        data, response = ctx.client.get_json(
            f"http://ip-api.com/json/{urllib.parse.quote(ip)}?fields={fields}",
            timeout=ctx.request_timeout(10),
            cancel=ctx.cancel,
        )
        if response.status == 200 and isinstance(data, dict) and data.get("status") == "success":
            return {"source": "ip-api.com", **data}
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        pass

    try:
        fallback, response = ctx.client.get_json(
            f"https://ipinfo.io/{urllib.parse.quote(ip)}/json",
            timeout=ctx.request_timeout(10),
            cancel=ctx.cancel,
        )
        if response.status == 200 and isinstance(fallback, dict) and fallback.get("ip"):
            loc = (fallback.get("loc") or "").split(",")
            org = fallback.get("org", "")
            asn, _, asname = org.partition(" ")
            return {
                "source": "ipinfo.io",
                "query": fallback.get("ip"),
                "status": "success",
                "country": fallback.get("country"),
                "regionName": fallback.get("region"),
                "city": fallback.get("city"),
                "zip": fallback.get("postal"),
                "lat": loc[0] if len(loc) == 2 else None,
                "lon": loc[1] if len(loc) == 2 else None,
                "timezone": fallback.get("timezone"),
                "isp": org,
                "org": org,
                "as": asn,
                "asname": asname,
            }
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        pass
    return {"status": "unavailable"}


def _shodan(ctx: ModuleContext, ip: str) -> dict:
    try:
        data, response = ctx.client.get_json(
            f"https://internetdb.shodan.io/{urllib.parse.quote(ip)}",
            timeout=ctx.request_timeout(12),
            cancel=ctx.cancel,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}
    if response.status == 404:
        return {
            "ports": [],
            "hostnames": [],
            "cpes": [],
            "vulns": [],
            "tags": [],
            "note": "Shodan no tiene datos para esta IP.",
        }
    if response.status != 200 or not isinstance(data, dict):
        return {"error": f"HTTP {response.status}"}
    return {
        "ports": data.get("ports") or [],
        "hostnames": data.get("hostnames") or [],
        "cpes": (data.get("cpes") or [])[:30],
        "vulns": (data.get("vulns") or [])[:50],
        "tags": data.get("tags") or [],
    }


def _rdap(ctx: ModuleContext, ip: str) -> dict:
    try:
        data, response = ctx.client.get_json(
            f"https://rdap.org/ip/{urllib.parse.quote(ip)}",
            headers={"Accept": "application/rdap+json"},
            timeout=ctx.request_timeout(15),
            cancel=ctx.cancel,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}
    if response.status != 200 or not isinstance(data, dict):
        return {"error": f"HTTP {response.status}"}
    entities = []
    for entity in data.get("entities") or []:
        vcard = entity.get("vcardArray") or []
        name = ""
        if isinstance(vcard, list) and len(vcard) > 1:
            for prop in vcard[1]:
                if isinstance(prop, list) and prop and str(prop[0]).lower() == "fn":
                    name = str(prop[3]) if len(prop) > 3 else ""
                    break
        if name:
            entities.append({"name": name, "roles": entity.get("roles") or []})
    return {
        "handle": data.get("handle", ""),
        "name": data.get("name", ""),
        "type": data.get("type", ""),
        "start": data.get("startAddress", ""),
        "end": data.get("endAddress", ""),
        "country": data.get("country", ""),
        "entities": entities[:8],
    }


def _ptr(ctx: ModuleContext, ip: str) -> list[str]:
    answer = doh.query(
        ctx.client,
        doh.reverse_name(ip),
        "PTR",
        timeout=ctx.request_timeout(8),
        cancel=ctx.cancel,
    )
    return [item["value"].rstrip(".") for item in answer.records]


def _inspect(ctx: ModuleContext, ip: str) -> dict:
    with ThreadPoolExecutor(max_workers=4) as pool:
        ptr_future = pool.submit(_ptr, ctx, ip)
        geo_future = pool.submit(_geo, ctx, ip)
        shodan_future = pool.submit(_shodan, ctx, ip)
        rdap_future = pool.submit(_rdap, ctx, ip)
        ptr = ptr_future.result()
        geo = geo_future.result()
        shodan = shodan_future.result()
        rdap = rdap_future.result()

    risk = []
    if _is_private(ip):
        risk.append("Dirección privada o reservada: no hay datos públicos de Internet.")
    if shodan.get("vulns"):
        risk.append(f"{len(shodan['vulns'])} CVEs conocidos en Shodan.")
    if shodan.get("ports"):
        risky = [
            port
            for port in shodan["ports"]
            if port in (21, 23, 25, 135, 139, 445, 1433, 3306, 3389, 5432, 5900, 6379, 9200, 11211, 27017)
        ]
        if risky:
            risk.append("Puertos sensibles expuestos: " + ", ".join(map(str, risky)))
    if geo.get("hosting"):
        risk.append("Proveedor de hosting/VPS.")
    if geo.get("proxy"):
        risk.append("Marcada como proxy/VPN.")

    sources = []
    if geo.get("source"):
        sources.append(Source(name=geo["source"], url="https://ip-api.com/"))
    if shodan and not shodan.get("error"):
        sources.append(Source(name="Shodan InternetDB", url=f"https://internetdb.shodan.io/{ip}"))
    if rdap and not rdap.get("error"):
        sources.append(Source(name="RDAP", url=f"https://rdap.org/ip/{ip}"))

    return {
        "ip": ip,
        "ptr": ptr,
        "geo": geo,
        "shodan": shodan,
        "rdap": rdap,
        "risk": risk,
        "sources": sources,
    }


@register_module(
    name="ip_intel",
    label="Inteligencia de IP",
    description="Geolocalización, ASN/ISP, PTR, RDAP y puertos/CVEs de Shodan InternetDB.",
    target_types={"domain", "ip", "url"},
    timeout=60,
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
            module="ip_intel",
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
                module="ip_intel",
                target=target,
                target_type=ctx.target.type.value,
                code="no_addresses",
                message=f"El host {host} no resuelve a ninguna dirección.",
                errors=errors,
            )
        warnings.append(f"IP(s) obtenidas resolviendo {resolved_from}.")

    ips = ips[:3]
    results = [_inspect(ctx, ip) for ip in ips]
    sources = []
    for item in results:
        sources.extend(item.pop("sources"))
    notes = []
    if len(ips) == 3:
        notes.append("Se analizan como máximo 3 direcciones.")
    if any(_is_private(ip) for ip in ips):
        warnings.append("El objetivo incluye direcciones privadas o reservadas.")

    return ModuleResult.ok(
        module="ip_intel",
        target=target,
        target_type=ctx.target.type.value,
        data={
            "query": target,
            "resolved_from": resolved_from,
            "ips": results,
            "notes": notes,
        },
        sources=sources,
        warnings=warnings,
    )
