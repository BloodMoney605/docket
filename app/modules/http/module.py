"""Análisis HTTP: cabeceras, cookies, tecnologías, políticas y score."""

from __future__ import annotations

import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ...core.errors import CancelledError, SecurityError, UpstreamError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

CHECKS = [
    ("https", "HTTPS", 10, "El sitio final usa HTTPS.", "Servir todo el sitio sobre HTTPS."),
    ("hsts", "Strict-Transport-Security", 20, "Fuerza HTTPS y evita downgrades.", "Añadir HSTS con max-age suficiente."),
    ("csp", "Content-Security-Policy", 25, "Mitiga XSS e inyección de contenido.", "Definir una CSP restrictiva."),
    ("xfo", "X-Frame-Options", 15, "Protege contra clickjacking.", "Añadir DENY o SAMEORIGIN."),
    ("xcto", "X-Content-Type-Options", 15, "Evita el sniffing de tipos MIME.", "Añadir nosniff."),
    ("referrer", "Referrer-Policy", 15, "Limita la fuga de URLs.", "Definir strict-origin-when-cross-origin o similar."),
]

TECH_RULES = [
    ("Cloudflare", ["cloudflare", "cf-ray"]),
    ("WordPress", ["wp-content", "wp-includes"]),
    ("Next.js", ["_next/static", "__next_data__"]),
    ("React", ["react-dom", "data-reactroot"]),
    ("Vue.js", ["vue.js", "vue.min.js"]),
    ("Angular", ["ng-version", "angular.min.js"]),
    ("Shopify", ["cdn.shopify.com"]),
    ("Drupal", ["drupal", "sites/default/files"]),
    ("Joomla", ["joomla", "/media/jui/"]),
    ("Magento", ["magento", "mage/cookies"]),
    ("Laravel", ["laravel_session"]),
    ("Django", ["csrfmiddlewaretoken"]),
    ("Ruby on Rails", ["csrf-param"]),
    ("Bootstrap", ["bootstrap.min.css"]),
    ("jQuery", ["jquery.min.js", "jquery.js"]),
    ("Google Analytics", ["google-analytics.com", "gtag("]),
    ("Google Tag Manager", ["googletagmanager.com/gtm.js"]),
    ("reCAPTCHA", ["recaptcha"]),
    ("Vercel", ["x-vercel-id"]),
    ("Netlify", ["netlify"]),
    ("AWS CloudFront", ["x-amz-cf-id", "cloudfront"]),
    ("Nginx", ["nginx"]),
    ("Apache", ["apache"]),
    ("IIS", ["microsoft-iis", "asp.net"]),
]


def _origin(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def _title(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not match:
        return ""
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())[:200]


def _meta(html: str) -> tuple[str, str]:
    description = ""
    patterns = (
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)',
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']*)',
    )
    for pattern in patterns:
        match = re.search(pattern, html, re.I | re.S)
        if match:
            description = match.group(1).strip()[:300]
            break
    generator = ""
    match = re.search(
        r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']*)', html, re.I | re.S
    )
    if match:
        generator = match.group(1).strip()
    return description, generator


def _cookies(headers: dict[str, list[str]]) -> list[dict]:
    cookies = []
    for raw in headers.get("set-cookie", []):
        parts = [part.strip() for part in raw.split(";")]
        if not parts or "=" not in parts[0]:
            continue
        name = parts[0].split("=", 1)[0].strip()
        attrs = " ".join(parts[1:]).lower()
        match = re.search(r"samesite=([a-z]+)", attrs)
        cookies.append(
            {
                "name": name,
                "secure": "secure" in attrs,
                "httponly": "httponly" in attrs,
                "samesite": match.group(1) if match else "",
            }
        )
    return cookies


def _technologies(headers: dict[str, list[str]], html: str) -> list[str]:
    blob = " ".join(f"{key}: {' '.join(values)}" for key, values in headers.items()).lower()
    body = html[:250_000].lower()
    found = [
        label
        for label, needles in TECH_RULES
        if any(needle in blob or needle in body for needle in needles)
    ]
    server = headers.get("server", [""])[0]
    if server:
        found.append(server.split("/")[0].strip())
    return sorted(set(filter(None, found)))


def _security(headers: dict[str, list[str]], final_url: str) -> tuple[list[dict], int]:
    present_map = {
        "https": final_url.startswith("https://"),
        "hsts": bool(headers.get("strict-transport-security")),
        "csp": bool(headers.get("content-security-policy")),
        "xfo": bool(headers.get("x-frame-options")),
        "xcto": bool(headers.get("x-content-type-options")),
        "referrer": bool(headers.get("referrer-policy")),
    }
    checks = []
    score = 0
    for key, label, points, advice, fix in CHECKS:
        present = bool(present_map.get(key))
        if present:
            score += points
        value = ""
        if key not in ("https",):
            value = ", ".join(headers.get(label.lower(), []))[:220]
        checks.append(
            {
                "key": key,
                "name": label,
                "present": present,
                "points": points if present else 0,
                "max_points": points,
                "value": value,
                "advice": advice,
                "fix": fix,
            }
        )
    return checks, score


def _fetch_file(ctx: ModuleContext, url: str) -> dict:
    try:
        response = ctx.client.fetch(
            url,
            timeout=ctx.request_timeout(8),
            cancel=ctx.cancel,
            max_bytes=300_000,
        )
    except CancelledError:
        raise
    except (UpstreamError, SecurityError) as exc:
        return {"found": False, "error": str(exc)}
    if response.status >= 400:
        return {"found": False, "status": response.status}
    return {"found": True, "status": response.status, "text": response.text, "url": url}


@register_module(
    name="http",
    label="Análisis HTTP",
    description="Estado, redirecciones, cabeceras, cookies, tecnologías, robots, sitemap y score.",
    target_types={"domain", "url"},
    timeout=45,
    options=("deep",),
)
def run(ctx: ModuleContext) -> ModuleResult:
    warnings: list[str] = []
    if ctx.target.type.value == "url":
        url = ctx.target.value
    else:
        url = f"https://{ctx.target.value}/"
    try:
        response = ctx.client.fetch(
            url,
            timeout=ctx.request_timeout(18),
            cancel=ctx.cancel,
            max_bytes=1_500_000,
        )
    except CancelledError:
        raise
    except SecurityError as exc:
        return ModuleResult.failure(
            module="http",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="blocked_target",
            message=str(exc),
        )
    except UpstreamError as exc:
        if ctx.target.type.value == "domain":
            fallback = f"http://{ctx.target.value}/"
            try:
                response = ctx.client.fetch(
                    fallback,
                    timeout=ctx.request_timeout(18),
                    cancel=ctx.cancel,
                    max_bytes=1_500_000,
                )
                url = fallback
                warnings.append(f"HTTPS no disponible ({exc}); se analizó HTTP.")
            except CancelledError:
                raise
            except (SecurityError, UpstreamError) as fallback_exc:
                return ModuleResult.failure(
                    module="http",
                    target=ctx.target.value,
                    target_type=ctx.target.type.value,
                    code="blocked_target" if isinstance(fallback_exc, SecurityError) else "http_unavailable",
                    message=f"{exc}; fallback HTTP: {fallback_exc}",
                )
        else:
            return ModuleResult.failure(
                module="http",
                target=ctx.target.value,
                target_type=ctx.target.type.value,
                code="http_unavailable",
                message=str(exc),
            )

    content_type = response.header("content-type")
    is_html = "html" in content_type.lower() or not content_type
    html = response.text if is_html else ""
    description, generator = _meta(html)
    technologies = _technologies(response.headers, html)
    if generator:
        technologies = sorted(set(technologies + [generator]))
    checks, score = _security(response.headers, response.final_url)
    cookies = _cookies(response.headers)
    forms = len(re.findall(r"<form\b", html, re.I)) if html else 0
    password_inputs = len(re.findall(r"type=[\"']password[\"']", html, re.I)) if html else 0

    robots = {"found": False, "status": None, "disallow": 0, "allow": 0, "sitemaps": []}
    sitemap = {"found": False, "status": None}
    if ctx.options.get("deep", True) and html:
        origin = _origin(response.final_url)
        with ThreadPoolExecutor(max_workers=2) as pool:
            robots_future = pool.submit(_fetch_file, ctx, origin + "/robots.txt")
            sitemap_future = pool.submit(_fetch_file, ctx, origin + "/sitemap.xml")
            robots_raw = robots_future.result()
            sitemap_raw = sitemap_future.result()

        if robots_raw.get("found"):
            text = robots_raw.get("text", "")
            robots = {
                "found": True,
                "status": robots_raw.get("status"),
                "disallow": len(re.findall(r"^\s*disallow:", text, re.I | re.M)),
                "allow": len(re.findall(r"^\s*allow:", text, re.I | re.M)),
                "sitemaps": re.findall(r"^\s*sitemap:\s*(\S+)", text, re.I | re.M)[:10],
            }
            if robots["sitemaps"]:
                sitemap = {
                    "found": True,
                    "status": None,
                    "url": robots["sitemaps"][0],
                    "via": "robots.txt",
                }
        if not sitemap.get("found") and sitemap_raw.get("found"):
            sitemap = {
                "found": True,
                "status": sitemap_raw.get("status"),
                "url": origin + "/sitemap.xml",
                "via": "directo",
            }
        if robots_raw.get("error"):
            warnings.append(f"robots.txt no disponible: {robots_raw['error']}")
        if sitemap_raw.get("error"):
            warnings.append(f"sitemap.xml no disponible: {sitemap_raw['error']}")

    if score < 60:
        warnings.append(f"Postura de cabeceras baja ({score}/100).")
    if response.final_url.startswith("http://"):
        warnings.append("El sitio final usa HTTP sin cifrar.")
    if password_inputs and not response.final_url.startswith("https://"):
        warnings.append("Hay formularios con contraseña sobre HTTP.")
    for cookie in cookies:
        if not cookie["secure"]:
            warnings.append(f"Cookie '{cookie['name']}' sin flag Secure.")
            break

    data = {
        "url": url,
        "final_url": response.final_url,
        "status": response.status,
        "reason": response.reason,
        "https": response.final_url.startswith("https://"),
        "redirects": response.redirects,
        "server": response.header("server"),
        "content_type": content_type,
        "content_length": len(response.body),
        "title": _title(html),
        "description": description,
        "technologies": technologies,
        "security_checks": checks,
        "security_score": score,
        "cookies": cookies,
        "forms": forms,
        "password_inputs": password_inputs,
        "robots": robots,
        "sitemap": sitemap,
        "headers": {
            key: values
            for key, values in response.headers.items()
            if key.lower() not in ("set-cookie", "set-cookie2")
        },
        "warnings": warnings,
    }
    return ModuleResult.ok(
        module="http",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        sources=[
            Source(name="HTTP", url=response.final_url),
            Source(name="robots.txt", url=_origin(response.final_url) + "/robots.txt"),
            Source(name="sitemap.xml", url=_origin(response.final_url) + "/sitemap.xml"),
        ],
        warnings=warnings,
    )
