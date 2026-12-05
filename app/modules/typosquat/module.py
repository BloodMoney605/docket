"""Typosquatting y detección defensiva de páginas clonadas.

Genera permutaciones del dominio y comprueba si resuelven y si publican una
página con indicios de suplantación (formulario de contraseña, marca en el
título, acción de formulario externa o título muy parecido al oficial).

Este módulo **no** clona páginas, no crea un evil twin y nunca envía
formularios ni credenciales. Solo analiza respuestas públicas.
"""

from __future__ import annotations

import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from html import unescape

from ...core import doh
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

MAX_CANDIDATES = 160
MAX_HTTP = 40
MAX_PAGE_BYTES = 300_000

MULTI_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au",
    "co.jp", "ne.jp", "or.jp", "com.br", "net.br", "org.br", "com.mx",
    "com.ar", "com.co", "com.pe", "com.cl", "co.nz", "co.za", "com.tr",
    "com.sg", "com.hk", "com.tw", "co.kr", "com.cn", "com.my", "co.id",
    "co.in", "net.in", "org.in", "com.pk", "com.eg", "com.sa", "com.ae",
    "co.il", "com.ua", "com.pl", "github.io", "appspot.com", "pages.dev",
    "vercel.app", "netlify.app", "herokuapp.com", "azurewebsites.net",
    "cloudfront.net", "s3.amazonaws.com",
}

TLDS = (
    "com", "net", "org", "info", "biz", "io", "co", "app", "dev", "online",
    "site", "xyz", "shop", "store", "support", "live", "me", "us", "uk",
)

KEYBOARD = {
    "q": "wa", "w": "qes", "e": "wrd", "r": "etf", "t": "ryg", "y": "tuh",
    "u": "yij", "i": "uok", "o": "ipl", "p": "ol", "a": "qsz", "s": "awdx",
    "d": "sefc", "f": "drgv", "g": "fthb", "h": "gyjn", "j": "hukm",
    "k": "jil", "l": "kop", "z": "asx", "x": "zsdc", "c": "xdfv",
    "v": "cfgb", "b": "vghn", "n": "bhjm", "m": "njk",
}
LOOKALIKES = {
    "a": "4", "b": "6", "e": "3", "g": "9", "i": "1", "l": "1",
    "o": "0", "s": "5", "t": "7", "z": "2",
}
PREFIXES = ("login-", "secure-", "account-", "verify-", "support-")
SUFFIXES = ("-login", "-secure", "-verify", "-support", "-online")


def _split_domain(value: str) -> tuple[str, str, str]:
    domain = str(value).strip().lower().rstrip(".")
    while True:
        match = re.match(r"^www\d*\.", domain)
        if not match:
            break
        trimmed = domain[match.end() :]
        if "." not in trimmed:
            break
        domain = trimmed
    labels = [label for label in domain.split(".") if label]
    if len(labels) < 2:
        return domain, domain, ""
    last_two = ".".join(labels[-2:])
    if last_two in MULTI_SUFFIXES and len(labels) >= 3:
        name = labels[-3]
        suffix = last_two
    else:
        name = labels[-2]
        suffix = labels[-1]
    return f"{name}.{suffix}", name, suffix


def _valid_domain(domain: str) -> bool:
    if not domain or len(domain) > 253 or ".." in domain:
        return False
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    for label in labels:
        if not 1 <= len(label) <= 63:
            return False
        if label.startswith("-") or label.endswith("-"):
            return False
        if not re.fullmatch(r"[a-z0-9-]+", label):
            return False
    return True


def _permutations(base: str, name: str, suffix: str) -> dict[str, str]:
    """Devuelve dominio -> tipo de permutación, sin duplicados."""
    found: dict[str, str] = {}

    def add_domain(candidate: str, kind: str) -> None:
        if candidate == base or not _valid_domain(candidate):
            return
        if len(found) < MAX_CANDIDATES:
            found.setdefault(candidate, kind)

    def add(label: str, kind: str) -> None:
        add_domain(f"{label}.{suffix}" if suffix else label, kind)

    for index in range(len(name)):
        add(name[:index] + name[index + 1 :], "omisión")
        add(name[:index] + name[index] * 2 + name[index + 1 :], "repetición")

    for index in range(len(name) - 1):
        swapped = name[:index] + name[index + 1] + name[index] + name[index + 2 :]
        add(swapped, "transposición")

    for index, char in enumerate(name):
        for replacement in LOOKALIKES.get(char, ""):
            add(name[:index] + replacement + name[index + 1 :], "homoglifo")
        for replacement in KEYBOARD.get(char, ""):
            add(name[:index] + replacement + name[index + 1 :], "tecla cercana")

    for index in range(1, len(name)):
        add(name[:index] + "-" + name[index:], "guion")

    for prefix in PREFIXES:
        add(prefix + name, "prefijo")
    for ending in SUFFIXES:
        add(name + ending, "sufijo")

    for tld in TLDS:
        if tld != suffix:
            add_domain(f"{name}.{tld}", "TLD")
    return found


def _resolve(ctx: ModuleContext, domain: str) -> tuple[list[str], bool]:
    ascii_domain = domain
    try:
        ascii_domain = domain.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    answer = doh.query(
        ctx.client,
        ascii_domain,
        "A",
        timeout=ctx.request_timeout(3),
        cancel=ctx.cancel,
    )
    ips = [record["value"] for record in answer.records]
    return ips, bool(answer.provider)


def _fetch(ctx: ModuleContext, domain: str):
    for scheme in ("https", "http"):
        try:
            response = ctx.client.fetch(
                f"{scheme}://{domain}/",
                timeout=ctx.request_timeout(6),
                cancel=ctx.cancel,
                max_bytes=MAX_PAGE_BYTES,
                retries=0,
            )
            return scheme, response
        except CancelledError:
            raise
        except Exception:  # noqa: BLE001
            continue
    return None, None


def _profile(html: str) -> dict:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    title = ""
    if title_match:
        title = re.sub(r"\s+", " ", unescape(title_match.group(1))).strip()[:220]
    password = bool(
        re.search(r"type\s*=\s*[\"']?password", html, re.I)
        or re.search(r"name\s*=\s*[\"']?(?:pass|password|pwd)", html, re.I)
    )
    forms = len(re.findall(r"<form\b", html, re.I))
    actions = re.findall(r"<form\b[^>]*\baction\s*=\s*[\"']([^\"']+)", html, re.I)
    text = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", unescape(text)).strip()
    return {
        "title": title,
        "password": password,
        "forms": forms,
        "actions": actions[:8],
        "text": text[:6000],
    }


def _external_action(action: str, domain: str) -> bool:
    if not action or action.startswith(("#", "/", "?", "mailto:", "tel:", "javascript:")):
        return False
    parsed = urllib.parse.urlsplit(action)
    return bool(parsed.hostname) and parsed.hostname.lower() != domain.lower()


def _risk(
    official: dict,
    profile: dict,
    domain: str,
    status: int | None,
) -> dict:
    brand = re.split(r"[-.]", domain.lower(), maxsplit=1)[0]
    title = profile.get("title", "") if profile else ""
    title_lower = title.lower()
    brand_match = bool(brand and brand in title_lower)
    similarity = 0.0
    if official.get("title") and title:
        similarity = SequenceMatcher(
            None, official["title"].lower(), title_lower
        ).ratio()
    external = any(
        _external_action(action, domain) for action in profile.get("actions", [])
    )
    password = bool(profile.get("password"))

    score = 0
    if status == 200:
        score += 15
    if password:
        score += 30
    if brand_match:
        score += 20
    if similarity >= 0.65:
        score += 20
    elif similarity >= 0.45:
        score += 10
    if external:
        score += 10
    clone = bool(password and (brand_match or similarity >= 0.5))
    if clone:
        score += 10
    score = min(score, 100)
    level = "alto" if score >= 70 else "medio" if score >= 40 else "bajo"
    reasons: list[str] = []
    if password:
        reasons.append("formulario con contraseña")
    if brand_match:
        reasons.append("marca en el título")
    if similarity >= 0.45:
        reasons.append(f"título similar ({similarity:.0%})")
    if external:
        reasons.append("formulario apunta a otro dominio")
    return {
        "brand_match": brand_match,
        "title_similarity": round(similarity, 3),
        "password_form": password,
        "external_form": external,
        "clone_suspected": clone,
        "risk_score": score,
        "risk_level": level,
        "reasons": reasons,
    }


@register_module(
    name="typosquat",
    label="Typosquatting y phishing",
    description=(
        "Permutaciones de dominio, resolución DNS y detección defensiva de "
        "páginas clonadas. No clona páginas ni envía formularios."
    ),
    target_types={"domain"},
    timeout=150,
    options=("http",),
)
def run(ctx: ModuleContext) -> ModuleResult:
    base, name, suffix = _split_domain(ctx.target.value)
    errors: list[dict] = []
    warnings: list[str] = [
        "Análisis defensivo: no se envían formularios, credenciales ni datos.",
    ]
    if base != ctx.target.value:
        warnings.append(
            f"Se analiza el dominio base {base} a partir de {ctx.target.value}."
        )

    check_http = ctx.options.get("http", True) is not False
    official: dict = {}
    official_response = None
    if check_http:
        _, official_response = _fetch(ctx, base)
        if official_response is not None and official_response.status == 200:
            official = _profile(official_response.text)
        else:
            warnings.append("No se pudo obtener la página oficial para comparar.")
    else:
        warnings.append("Comparación HTTP desactivada por opción.")

    generated = _permutations(base, name, suffix)
    if not generated:
        return ModuleResult.failure(
            module="typosquat",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="no_candidates",
            message="No se pudieron generar permutaciones para el dominio.",
            warnings=warnings,
        )

    resolved: list[tuple[str, str, list[str]]] = []

    def check(entry):
        domain, kind = entry
        ctx.check_cancelled()
        try:
            ips, responded = _resolve(ctx, domain)
        except CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return None, str(exc)
        if ips:
            return (domain, kind, ips), None
        return None, None

    with ThreadPoolExecutor(max_workers=10) as pool:
        for item, error in pool.map(check, generated.items()):
            if error:
                errors.append({"code": "dns_error", "message": error})
            if item:
                resolved.append(item)

    results: list[dict] = []
    http_checked = 0
    if check_http:
        def inspect(item):
            nonlocal http_checked
            domain, kind, ips = item
            ctx.check_cancelled()
            scheme, response = _fetch(ctx, domain)
            http_checked += 1
            profile = _profile(response.text) if response is not None else {}
            status = response.status if response is not None else None
            risk = _risk(official, profile, domain, status)
            return {
                "domain": domain,
                "kind": kind,
                "ips": ips,
                "http_scheme": scheme or "",
                "status": status,
                "title": profile.get("title", ""),
                "final_url": getattr(response, "final_url", "") if response else "",
                **risk,
            }

        to_inspect = resolved[:MAX_HTTP]
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(inspect, to_inspect))
        if len(resolved) > MAX_HTTP:
            warnings.append(
                f"Se analizaron por HTTP {MAX_HTTP} de {len(resolved)} dominios resueltos."
            )
    else:
        results = [
            {
                "domain": domain,
                "kind": kind,
                "ips": ips,
                "http_scheme": "",
                "status": None,
                "title": "",
                "final_url": "",
                "brand_match": False,
                "title_similarity": 0.0,
                "password_form": False,
                "external_form": False,
                "clone_suspected": False,
                "risk_score": 0,
                "risk_level": "bajo",
                "reasons": [],
            }
            for domain, kind, ips in resolved[:MAX_CANDIDATES]
        ]

    results.sort(
        key=lambda item: (
            item["risk_score"],
            item["status"] == 200,
            item["domain"],
        ),
        reverse=True,
    )
    suspicious = [item for item in results if item["risk_score"] >= 40]
    clones = [item for item in results if item["clone_suspected"]]
    if not generated:
        warnings.append("Sin candidatos generados.")
    if not resolved:
        warnings.append("Ninguna permutación resolvió por DNS.")
    if errors:
        warnings.append("Algunas resoluciones DNS fallaron; el resultado es parcial.")

    data = {
        "base": base,
        "requested": ctx.target.value,
        "generated": len(generated),
        "resolved": len(resolved),
        "http_checked": http_checked,
        "official": {
            "status": getattr(official_response, "status", None) if official_response else None,
            "title": official.get("title", ""),
            "password_form": bool(official.get("password")),
        },
        "summary": {
            "suspicious": len(suspicious),
            "clone_suspected": len(clones),
            "high": len([item for item in results if item["risk_level"] == "alto"]),
            "medium": len([item for item in results if item["risk_level"] == "medio"]),
        },
        "candidates": results,
        "notes": [
            "No se envían formularios ni credenciales.",
            "Un clon se marca como sospechoso, no como phishing confirmado.",
            "Las permutaciones se generan localmente; no se consulta un servicio externo de marcas.",
        ],
    }
    sources = [
        Source(name="Generación local", url=""),
        Source(name="DNS-over-HTTPS", url="https://cloudflare-dns.com/dns-query"),
    ]
    if check_http:
        sources.append(Source(name="HTTP público", url=""))
    status = "partial" if errors else "ok"
    if status == "partial":
        return ModuleResult.partial(
            module="typosquat",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    return ModuleResult.ok(
        module="typosquat",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )
