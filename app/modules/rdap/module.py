"""Módulo RDAP para dominios y direcciones IP."""

from __future__ import annotations

import urllib.parse

from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module


def _vcard(entity: dict) -> dict:
    out: dict[str, str] = {}
    vcard = entity.get("vcardArray")
    if not isinstance(vcard, list) or len(vcard) < 2 or not isinstance(vcard[1], list):
        return out
    for prop in vcard[1]:
        if not isinstance(prop, list) or len(prop) < 4:
            continue
        name = str(prop[0]).lower()
        value = prop[3]
        if isinstance(value, list):
            value = " ".join(str(part) for part in value if part)
        if not value:
            continue
        if name == "fn":
            out.setdefault("name", str(value))
        elif name == "org":
            out.setdefault("org", str(value))
        elif name == "email":
            out.setdefault("email", str(value).replace("mailto:", ""))
        elif name == "tel":
            out.setdefault("phone", str(value).replace("tel:", ""))
    return out


def _entities(entities: list, depth: int = 0) -> list[dict]:
    result: list[dict] = []
    if not isinstance(entities, list) or depth > 2:
        return result
    for entity in entities:
        if not isinstance(entity, dict):
            continue
        entry = {
            "roles": entity.get("roles") or [],
            "handle": entity.get("handle", ""),
            **_vcard(entity),
        }
        children = _entities(entity.get("entities") or [], depth + 1)
        if children:
            entry["sub_entities"] = children
        if any(entry.get(key) for key in ("name", "org", "email", "phone")) or entry["roles"]:
            result.append(entry)
    return result


def _find(entities: list[dict], role: str) -> dict | None:
    for entity in entities:
        if role in (entity.get("roles") or []) and (
            entity.get("name") or entity.get("org") or entity.get("email")
        ):
            return entity
    return None


def _fetch(ctx: ModuleContext, url: str):
    try:
        data, response = ctx.client.get_json(
            url,
            headers={"Accept": "application/rdap+json"},
            timeout=ctx.request_timeout(15),
            cancel=ctx.cancel,
        )
        return data, response, None
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return None, None, str(exc)


def _bootstrap_domain(ctx: ModuleContext, domain: str):
    """Fallback directo al registro cuando rdap.org falla o devuelve HTML."""
    tld = domain.rsplit(".", 1)[-1]
    data, response, error = _fetch(ctx, "https://data.iana.org/rdap/dns.json")
    if not isinstance(data, dict):
        return None, response, error or "bootstrap IANA no disponible"
    for service in data.get("services") or []:
        if not isinstance(service, list) or len(service) < 2:
            continue
        tlds, endpoints = service[0], service[1]
        if tld not in tlds or not endpoints:
            continue
        url = f"{endpoints[0].rstrip('/')}/domain/{urllib.parse.quote(domain)}"
        return _fetch(ctx, url)
    return None, None, "TLD sin endpoint RDAP en el bootstrap"


@register_module(
    name="rdap",
    label="WHOIS / RDAP",
    description="Registrador, fechas, estados, nameservers, contactos y red para dominios e IPs.",
    target_types={"domain", "ip"},
    timeout=30,
)
def run(ctx: ModuleContext) -> ModuleResult:
    kind = "ip" if ctx.target.type.value == "ip" else "domain"
    url = f"https://rdap.org/{kind}/{urllib.parse.quote(ctx.target.value)}"
    data, response, error = _fetch(ctx, url)

    if (response is None or response.status != 200 or not isinstance(data, dict)) and kind == "domain":
        data, response, bootstrap_error = _bootstrap_domain(ctx, ctx.target.value)
        if data is None:
            error = error or bootstrap_error

    if response is not None and response.status == 404:
        return ModuleResult.failure(
            module="rdap",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="not_found",
            message="RDAP no tiene datos para este objetivo.",
        )
    if response is None or response.status != 200 or not isinstance(data, dict):
        return ModuleResult.failure(
            module="rdap",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="rdap_unavailable",
            message=f"No se pudo consultar RDAP: {error or 'respuesta inválida'}",
        )

    entities = _entities(data.get("entities") or [])
    registrar = _find(entities, "registrar")
    abuse = _find(entities, "abuse")
    if not abuse and registrar:
        abuse = _find(registrar.get("sub_entities") or [], "abuse")

    events = {
        str(event.get("eventAction")): event.get("eventDate")
        for event in data.get("events") or []
        if event.get("eventAction")
    }
    nameservers = sorted(
        {
            (ns.get("ldhName") or ns.get("unicodeName") or "").lower()
            for ns in data.get("nameservers") or []
            if ns.get("ldhName") or ns.get("unicodeName")
        }
    )

    warnings: list[str] = []
    if kind == "domain":
        result_data = {
            "query": ctx.target.value,
            "kind": "domain",
            "handle": data.get("handle", ""),
            "name": data.get("ldhName") or data.get("unicodeName") or ctx.target.value,
            "status": data.get("status") or [],
            "events": events,
            "registrar": (registrar or {}).get("org") or (registrar or {}).get("name") or "",
            "registrar_email": (registrar or {}).get("email", ""),
            "abuse_email": (abuse or {}).get("email", ""),
            "nameservers": nameservers,
            "dnssec": bool((data.get("secureDNS") or {}).get("delegationSigned")),
            "entities": entities[:30],
        }
        if not result_data["registrar"]:
            warnings.append("El registro no expone el registrador en RDAP.")
        if not result_data["abuse_email"]:
            warnings.append("No se encontró un contacto de abuso público.")
    else:
        result_data = {
            "query": ctx.target.value,
            "kind": "ip",
            "handle": data.get("handle", ""),
            "name": data.get("name", ""),
            "type": data.get("type", ""),
            "start_address": data.get("startAddress", ""),
            "end_address": data.get("endAddress", ""),
            "country": data.get("country", ""),
            "status": data.get("status") or [],
            "events": events,
            "entities": entities[:30],
        }
        if not result_data["country"]:
            warnings.append("El RIR no devolvió país para este bloque.")

    return ModuleResult.ok(
        module="rdap",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=result_data,
        sources=[Source(name="RDAP", url=response.final_url or url)],
        warnings=warnings,
    )
