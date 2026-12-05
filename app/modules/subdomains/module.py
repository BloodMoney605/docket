"""Descubrimiento de subdominios con Certificate Transparency y diccionario."""

from __future__ import annotations

import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ...core import doh
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

WORDLIST = [
    "www", "mail", "webmail", "smtp", "imap", "pop", "mx", "email", "correo",
    "api", "app", "apps", "dev", "staging", "stage", "test", "testing",
    "qa", "uat", "prod", "beta", "demo", "sandbox", "preview",
    "admin", "panel", "dashboard", "portal", "intranet", "extranet", "vpn",
    "remote", "ssh", "ftp", "sftp", "ns1", "ns2", "dns", "cdn", "static",
    "assets", "media", "img", "images", "files", "docs", "wiki", "blog",
    "shop", "store", "pay", "payments", "billing", "support", "help", "status",
    "monitor", "grafana", "jenkins", "git", "gitlab", "registry", "docker",
    "cloud", "s3", "storage", "db", "database", "sql", "mysql", "postgres",
    "redis", "cache", "proxy", "gateway", "edge", "origin", "m", "mobile",
]


def _enumeration_domain(value: str) -> str:
    """Usa el dominio base cuando el objetivo es un host ``www``.

    Consultar ``%.www.google.com`` en crt.sh no devuelve los subdominios de
    Google. Para un host ``www.N`` (o ``www2.N``) se enumera ``N``. No se
    recorta cualquier etiqueta para no convertir ``foo.co.uk`` en ``co.uk``.
    """
    domain = str(value).strip().lower().rstrip(".")
    while True:
        match = re.match(r"^www\d*\.", domain)
        if not match:
            break
        trimmed = domain[match.end() :]
        if "." not in trimmed:
            break
        domain = trimmed
    return domain or str(value).strip().lower().rstrip(".")


def _from_crt(ctx: ModuleContext, domain: str) -> tuple[set[str], str | None]:
    url = f"https://crt.sh/?q=%25.{urllib.parse.quote(domain)}&output=json"
    try:
        data, response = ctx.client.get_json(
            url,
            timeout=ctx.request_timeout(20),
            cancel=ctx.cancel,
            retries=0,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return set(), f"crt.sh: {exc}"
    if response.status != 200:
        return set(), f"crt.sh: HTTP {response.status}"
    if not isinstance(data, list):
        return set(), "crt.sh: respuesta inesperada"

    names: set[str] = set()
    for row in data:
        if not isinstance(row, dict):
            continue
        for name in str(row.get("name_value", "")).splitlines():
            name = name.strip().lower().lstrip("*.").rstrip(".")
            # crt.sh a veces incluye correos o valores no hospedables.
            if "@" in name or not re.fullmatch(r"[a-z0-9_.-]+", name):
                continue
            if any(not label for label in name.split(".")):
                continue
            if name == domain or name.endswith("." + domain):
                names.add(name)
    return names, None


def _from_certspotter(ctx: ModuleContext, domain: str) -> tuple[set[str], str | None]:
    url = (
        "https://api.certspotter.com/v1/issuances?"
        f"domain={urllib.parse.quote(domain)}&include_subdomains=true&expand=dns_names"
    )
    try:
        data, response = ctx.client.get_json(
            url, timeout=ctx.request_timeout(20), cancel=ctx.cancel, retries=0
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return set(), f"CertSpotter: {exc}"
    if response.status != 200:
        return set(), f"CertSpotter: HTTP {response.status}"
    if not isinstance(data, list):
        return set(), "CertSpotter: respuesta inesperada"

    names: set[str] = set()
    for row in data:
        if not isinstance(row, dict):
            continue
        for name in row.get("dns_names") or []:
            value = str(name).strip().lower().lstrip("*.").rstrip(".")
            if "@" in value or not re.fullmatch(r"[a-z0-9_.-]+", value):
                continue
            if value == domain or value.endswith("." + domain):
                names.add(value)
    return names, None


def _from_hackertarget(ctx: ModuleContext, domain: str) -> tuple[set[str], str | None]:
    url = f"https://api.hackertarget.com/hostsearch/?q={urllib.parse.quote(domain)}"
    try:
        response = ctx.client.fetch(
            url,
            timeout=ctx.request_timeout(20),
            cancel=ctx.cancel,
            max_bytes=500_000,
            retries=0,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return set(), f"HackerTarget: {exc}"
    if response.status != 200:
        return set(), f"HackerTarget: HTTP {response.status}"
    text = response.text.strip()
    if not text or "error" in text.lower()[:80] or "<html" in text.lower():
        return set(), "HackerTarget: respuesta inválida"

    names: set[str] = set()
    for line in text.splitlines():
        value = line.split(",", 1)[0].strip().lower().rstrip(".")
        if "@" in value or not re.fullmatch(r"[a-z0-9_.-]+", value):
            continue
        if value == domain or value.endswith("." + domain):
            names.add(value)
    return names, None


def _resolve(ctx: ModuleContext, host: str) -> tuple[list[str], bool]:
    answer = doh.query(
        ctx.client,
        host,
        "A",
        timeout=ctx.request_timeout(3),
        cancel=ctx.cancel,
    )
    return [item["value"] for item in answer.records], answer.provider is not None


@register_module(
    name="subdomains",
    label="Subdominios",
    description="Certificate Transparency (crt.sh) + diccionario DNS + resolución.",
    target_types={"domain"},
    timeout=90,
    options=("brute",),
)
def run(ctx: ModuleContext) -> ModuleResult:
    requested = ctx.target.value
    domain = _enumeration_domain(requested)
    errors: list[dict] = []
    sources: list[Source] = [
        Source(name="crt.sh", url="https://crt.sh/"),
        Source(name="CertSpotter", url="https://certspotter.com/"),
        Source(name="HackerTarget", url="https://hackertarget.com/"),
    ]
    brute_enabled = ctx.options.get("brute", True) is not False

    with ThreadPoolExecutor(max_workers=2) as pool:
        crt_future = pool.submit(_from_crt, ctx, domain)
        cert_future = pool.submit(_from_certspotter, ctx, domain)
        hacker_future = pool.submit(_from_hackertarget, ctx, domain)
        brute_future = pool.submit(_brute, ctx, domain) if brute_enabled else None
        crt_names, crt_error = crt_future.result()
        cert_names, cert_error = cert_future.result()
        hacker_names, hacker_error = hacker_future.result()
        brute_map = brute_future.result() if brute_future else {}

    if crt_error:
        errors.append({"code": "crt_failed", "message": crt_error})
    if cert_error:
        errors.append({"code": "certspotter_failed", "message": cert_error})
    if hacker_error:
        errors.append({"code": "hackertarget_failed", "message": hacker_error})
    brute_disabled = not brute_enabled

    merged: dict[str, set[str]] = {}
    ips_map: dict[str, list[str]] = {}
    for name in crt_names:
        merged.setdefault(name, set()).add("crt.sh")
    for name in cert_names:
        merged.setdefault(name, set()).add("certspotter")
    for name in hacker_names:
        merged.setdefault(name, set()).add("hackertarget")
    for name, ips in brute_map.items():
        merged.setdefault(name, set()).add("dns")
        ips_map[name] = ips

    pending = sorted(merged.items(), key=lambda item: (item[0].count("."), item[0]))
    total = len(pending)
    capped = pending[:200]

    def resolve(entry):
        host, providers = entry
        if host in ips_map:
            return {"host": host, "ips": ips_map[host], "sources": sorted(providers)}
        try:
            ips, responded = _resolve(ctx, host)
        except CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {"host": host, "ips": [], "sources": sorted(providers), "error": str(exc)}
        if responded:
            sources.append(Source(name="DoH", url="https://cloudflare-dns.com/dns-query"))
        return {"host": host, "ips": ips, "sources": sorted(providers)}

    with ThreadPoolExecutor(max_workers=20) as pool:
        hosts = list(pool.map(resolve, capped))
    warnings: list[str] = []
    if brute_disabled:
        warnings.append("Diccionario DNS desactivado por opción.")
    if total > len(capped):
        warnings.append(f"Se muestran {len(capped)} de {total} subdominios.")
    if not total:
        warnings.append("No se encontraron subdominios con las fuentes consultadas.")
    if crt_error:
        warnings.append("crt.sh no respondió; se usó CertSpotter como respaldo.")
    if domain != requested:
        warnings.append(
            f"Se normalizó {requested} a {domain} para enumerar subdominios."
        )

    data = {
        "domain": domain,
        "requested": requested,
        "total": total,
        "shown": len(hosts),
        "sources": {
            "crt.sh": len(crt_names),
            "certspotter": len(cert_names),
            "hackertarget": len(hacker_names),
            "dns": len(brute_map),
        },
        "hosts": hosts,
    }
    if not total and crt_error and not brute_enabled:
        return ModuleResult.failure(
            module="subdomains",
            target=domain,
            target_type=ctx.target.type.value,
            code="subdomains_unavailable",
            message="No se pudo consultar ninguna fuente de subdominios.",
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    status = "partial" if errors else "ok"
    if status == "partial":
        return ModuleResult.partial(
            module="subdomains",
            target=domain,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    return ModuleResult.ok(
        module="subdomains",
        target=domain,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )


def _brute(ctx: ModuleContext, domain: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}

    def check(word: str):
        ctx.check_cancelled()
        host = f"{word}.{domain}"
        try:
            ips, _responded = _resolve(ctx, host)
        except CancelledError:
            raise
        except Exception:  # noqa: BLE001
            return None
        if ips:
            return host, ips
        return None

    with ThreadPoolExecutor(max_workers=12) as pool:
        for result in pool.map(check, WORDLIST):
            if result:
                found[result[0]] = result[1]
    return found
