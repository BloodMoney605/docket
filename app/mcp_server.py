"""MCP server: expose the OSINT modules to AI agents.

The server speaks the Model Context Protocol over stdio by default, so it can
be plugged into Claude Desktop, Cursor, VS Code, Windsurf or any other MCP
client.  It does not require an API key and it never scans private networks:
every tool reuses the same validators and SSRF-safe HTTP client as the web
dashboard.

Run it directly:

    python -m app.mcp_server

or, after ``pip install -e ".[mcp]"``:

    docket-mcp
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Literal

try:  # MCP >= 2.0
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - MCP 1.x compatibility
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[no-redef]

import app.modules  # noqa: F401  (registers every module)
from . import APP_NAME, APP_VERSION
from .core.config import Settings, get_settings
from .core.errors import CancelledError, ModuleTimeoutError, ValidationError
from .core.graph import build_graph
from .core.report import build_report
from .core.results import ModuleResult, utc_now_iso
from .core.timeline import build_timeline
from .engine.context import ModuleContext
from .engine.planner import plan_for, validate_mode
from .engine.registry import DEFAULT_REGISTRY
from .security.net import SafeHTTPClient
from .security.targets import TargetType, build_target

logger = logging.getLogger("mcp")

INSTRUCTIONS = {
    "en": """\
Docket is a local-first OSINT toolkit. It only reads public information from
official APIs and public web endpoints; it never performs intrusive scans.

Recommended workflow:
1. If you are not sure what the user gave you, call `detect_target` first.
2. For a focused question use a specific tool (DNS, RDAP, TLS, HTTP, email,
   GitHub, username, phone, IP intelligence, subdomains, typosquatting,
   Wayback, Google dorks or the local toolbox).
3. For a broad first pass use `investigate`. Start with mode="fast"; use
   mode="full" only when the user explicitly wants a deeper sweep, because it
   is slower and queries more public sources.
4. Cite the `sources` returned by each tool and mention warnings. Results are
   evidence, not conclusions: correlations must be verified by a human.

Privacy and authorization: use these tools only for legitimate, authorized
research. Do not use them to harass, dox or surveil people.
""",
    "es": """\
Docket es una caja de herramientas OSINT local-first. Solo lee información
pública de APIs oficiales y endpoints web públicos; nunca hace escaneos
intrusivos.

Flujo recomendado:
1. Si no estás seguro de qué te dio el usuario, llamá primero a `detect_target`.
2. Para una pregunta puntual usá una herramienta específica (DNS, RDAP, TLS,
   HTTP, email, GitHub, usuario, teléfono, inteligencia de IP, subdominios,
   typosquatting, Wayback, dorks o la caja de herramientas).
3. Para una primera pasada amplia usá `investigate`. Empezá con mode="fast";
   usá mode="full" solo si el usuario pide un barrido más profundo, porque es
   más lento y consulta más fuentes públicas.
4. Citá las `sources` que devuelve cada herramienta y mencioná los warnings.
   Los resultados son evidencia, no conclusiones: las correlaciones las tiene
   que verificar una persona.

Privacidad y autorización: usá estas herramientas solo para investigación
legítima y autorizada. No las uses para acosar, doxear ni vigilar personas.
""",
}


def _server_name() -> str:
    return f"{APP_NAME} OSINT"


CURRENT_LANG = "en"


def _normalize_lang(value: str | None = None) -> str:
    raw = (value or os.environ.get("DOCKET_MCP_LANG") or "en").strip().lower()
    return raw if raw in ("es", "en") else "en"


# ---------------------------------------------------------------------------
# Execution helpers
# ---------------------------------------------------------------------------


HINTS = {
    "en": {
        "invalid_target": "Run detect_target first to see the expected format.",
        "incompatible_target": "Use a tool whose description accepts this target type.",
        "timeout": "Increase DOCKET_MODULE_TIMEOUT or use a narrower tool.",
        "module_error": "Check the module name and the target; try again with a narrower tool.",
        "http_unavailable": (
            "If you passed a URL, retry with the bare domain to allow the HTTP "
            "fallback, or verify the certificate."
        ),
        "blocked_target": (
            "Docket blocks private networks, loopback, link-local and cloud metadata "
            "endpoints by design."
        ),
        "rate_limited": "Set GITHUB_TOKEN to raise the GitHub API limit.",
        "invalid_port": "Use a port between 1 and 65535.",
        "module_unavailable": "This module is visible for reference only and is intentionally not usable.",
        "no_results": "Check the per-module errors; try a different tool or target.",
    },
    "es": {
        "invalid_target": "Ejecutá detect_target primero para ver el formato esperado.",
        "incompatible_target": "Usá una herramienta que acepte este tipo de objetivo.",
        "timeout": "Aumentá DOCKET_MODULE_TIMEOUT o usá una herramienta más específica.",
        "module_error": "Revisá el nombre del módulo y el objetivo; probá una herramienta más específica.",
        "http_unavailable": (
            "Si pasaste una URL, probá con el dominio sin esquema para permitir el "
            "fallback HTTP, o verificá el certificado."
        ),
        "blocked_target": (
            "Docket bloquea redes privadas, loopback, link-local y metadata cloud por diseño."
        ),
        "rate_limited": "Configurá GITHUB_TOKEN para ampliar el límite de GitHub.",
        "invalid_port": "Usá un puerto entre 1 y 65535.",
        "module_unavailable": "Este módulo sólo se muestra como referencia y no es utilizable.",
        "no_results": "Revisá los errores por módulo; probá otra herramienta u objetivo.",
    },
}


def _add_hint(payload: dict[str, Any]) -> dict[str, Any]:
    error = payload.get("error")
    if isinstance(error, dict):
        hint = HINTS[CURRENT_LANG].get(str(error.get("code") or ""))
        if hint:
            error.setdefault("hint", hint)
    return payload


def _redact(text: str, settings: Settings) -> str:
    value = str(text)
    for secret in settings.redaction_values():
        value = value.replace(secret, "[REDACTED]")
    return value


def _error(
    module: str,
    target: str,
    target_type: str,
    code: str,
    message: str,
    *,
    duration_ms: int = 0,
) -> dict[str, Any]:
    return _add_hint(
        {
            "ok": False,
            "module": module,
            "target": target,
            "target_type": target_type,
            "status": "error",
            "duration_ms": duration_ms,
            "error": {"code": code, "message": message},
        }
    )


def _timed_run(
    module_name: str,
    value: str,
    *,
    target_type: str | TargetType | None = None,
    options: dict[str, Any] | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Run one module with a hard wall-clock timeout.

    Modules are cooperative: they check ``ctx.cancel`` and their own deadline.
    The extra thread wrapper guarantees that a stuck network call cannot block
    the MCP response forever.
    """
    try:
        spec = DEFAULT_REGISTRY.require(module_name)
    except ValidationError as exc:
        return _error(module_name, value, str(target_type or ""), "unknown_module", str(exc))

    if not spec.available:
        return _error(
            module_name,
            value,
            str(target_type or ""),
            "module_unavailable",
            spec.unavailable_reason or f"{module_name} is not available.",
        )

    try:
        target = build_target(value, target_type)
    except ValidationError as exc:
        return _error(module_name, value, str(target_type or ""), "invalid_target", str(exc))

    if target.type.value not in spec.target_types:
        allowed = ", ".join(sorted(spec.target_types))
        return _error(
            module_name,
            target.value,
            target.type.value,
            "incompatible_target",
            f"{module_name} accepts {allowed}; received {target.type.value}.",
        )

    try:
        settings = get_settings()
    except Exception as exc:  # noqa: BLE001 - configuration is user input
        return _error(module_name, target.value, target.type.value, "config_error", str(exc))

    effective_timeout = float(timeout or spec.timeout or settings.module_timeout)
    effective_timeout = max(1.0, min(effective_timeout, 300.0))
    holder: dict[str, Any] = {}
    started = time.monotonic()

    def worker() -> None:
        client = SafeHTTPClient(settings)
        context = ModuleContext(
            target=target,
            options=dict(options or {}),
            settings=settings,
            client=client,
            logger=logging.getLogger(f"mcp.{module_name}"),
            deadline=time.monotonic() + effective_timeout,
        )
        holder["context"] = context
        try:
            result = spec.runner(context)
            if not isinstance(result, ModuleResult):
                raise TypeError("The module did not return a ModuleResult.")
            holder["result"] = result
        except BaseException as exc:  # noqa: BLE001 - returned to the agent
            holder["error"] = exc

    thread = threading.Thread(target=worker, name=f"mcp-{module_name}", daemon=True)
    thread.start()
    thread.join(effective_timeout + 0.5)
    duration_ms = int((time.monotonic() - started) * 1000)

    if thread.is_alive():
        context = holder.get("context")
        if isinstance(context, ModuleContext):
            context.cancel.set()
        return _error(
            module_name,
            target.value,
            target.type.value,
            "timeout",
            f"{module_name} exceeded the {effective_timeout:.0f}s limit.",
            duration_ms=duration_ms,
        )

    error = holder.get("error")
    if isinstance(error, CancelledError):
        return _error(
            module_name, target.value, target.type.value, "cancelled", str(error), duration_ms=duration_ms
        )
    if isinstance(error, ModuleTimeoutError):
        return _error(
            module_name, target.value, target.type.value, "timeout", str(error), duration_ms=duration_ms
        )
    if isinstance(error, ValidationError):
        return _error(
            module_name,
            target.value,
            target.type.value,
            "invalid_input",
            _redact(str(error), settings),
            duration_ms=duration_ms,
        )
    if error is not None:
        logger.exception("MCP module %s failed", module_name, exc_info=error)
        return _error(
            module_name,
            target.value,
            target.type.value,
            "module_error",
            _redact(str(error) or error.__class__.__name__, settings),
            duration_ms=duration_ms,
        )

    result = holder.get("result")
    if not isinstance(result, ModuleResult):
        return _error(
            module_name,
            target.value,
            target.type.value,
            "module_error",
            "The module returned no result.",
            duration_ms=duration_ms,
        )

    result.duration_ms = duration_ms
    result.warnings = [_redact(item, settings) for item in result.warnings]
    for item in result.errors:
        item["message"] = _redact(item.get("message", ""), settings)
    payload = result.to_dict()
    payload["ok"] = result.status in ("ok", "partial")
    payload["duration_ms"] = duration_ms
    if result.status == "error":
        first = result.errors[0] if result.errors else {}
        payload["error"] = {
            "code": str(first.get("code") or "module_error"),
            "message": str(first.get("message") or "The module returned an error."),
        }
    elif result.status == "cancelled":
        payload["error"] = {
            "code": "cancelled",
            "message": "The module was cancelled before it finished.",
        }
    return _add_hint(payload)


def _detect(value: str) -> dict[str, Any]:
    try:
        target = build_target(value)
    except ValidationError as exc:
        return {
            "ok": False,
            "error": {"code": "invalid_target", "message": str(exc)},
        }
    return {
        "ok": True,
        "input": value,
        "value": target.value,
        "target_type": target.type.value,
    }


def _github_target_type(value: str) -> str:
    return "github_repo" if "/" in value.strip() else "username"


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


def detect_target(value: str) -> dict[str, Any]:
    """Classify a raw target as domain, IP, URL, email, username, GitHub repo or text.

    Use this first when the user gives you an ambiguous string. It does not make
    network requests. Returns the normalized value and the detected type.
    """
    return _detect(value)


def dns_lookup(domain: str) -> dict[str, Any]:
    """Resolve A, AAAA, MX, NS, TXT, SOA, CNAME and CAA records for a domain.

    Uses DNS-over-HTTPS with TTLs. Use it for DNS reconnaissance, mail routing,
    SPF/DMARC discovery and subdomain hints. Pass a bare domain such as
    "example.com", not a URL.
    """
    return _timed_run("dns", domain, target_type="domain")


def whois_lookup(target: str) -> dict[str, Any]:
    """Look up RDAP/WHOIS registration data for a domain or IP address.

    Returns registrar, dates, statuses, nameservers, contacts, abuse contact,
    DNSSEC information and network data when available.
    """
    return _timed_run("rdap", target)


def subdomain_scan(domain: str) -> dict[str, Any]:
    """Discover subdomains from Certificate Transparency (crt.sh, CertSpotter),
    HackerTarget and a DNS dictionary.

    This is slower than the other tools (it queries several public sources).
    Use it only when the user explicitly wants subdomain enumeration.
    """
    return _timed_run("subdomains", domain, target_type="domain")


def typosquatting_scan(domain: str, check_http: bool = False) -> dict[str, Any]:
    """Generate typosquatting permutations of a domain and check which ones
    resolve. Set check_http=True to also inspect clone/login pages (slower).

    Use it for brand protection and phishing investigations. The default only
    checks DNS; clone detection fetches up to 40 resolved pages and can take a
    couple of minutes.
    """
    return _timed_run(
        "typosquat",
        domain,
        target_type="domain",
        options={"http": bool(check_http)},
        timeout=150 if check_http else 75,
    )


def tls_certificate(host: str, port: int = 443) -> dict[str, Any]:
    """Inspect the TLS certificate of a domain or URL.

    Returns issuer, subject, validity window, days remaining, SANs, cipher,
    TLS version and SHA-256 fingerprint. Use port 443 unless the user says
    otherwise.
    """
    return _timed_run("tls", host, options={"port": int(port)})


def http_headers(url_or_domain: str) -> dict[str, Any]:
    """Fetch a public web page and analyze status, redirects, headers, cookies,
    technologies, robots.txt, sitemap.xml and a security-header score (0-100).

    Pass a URL or a bare domain. The client blocks private networks and cloud
    metadata endpoints.
    """
    return _timed_run("http", url_or_domain)


def wayback_history(url_or_domain: str) -> dict[str, Any]:
    """Query the Internet Archive Wayback Machine for first/last capture,
    capture count and archived links.

    Use it to find old content, deleted pages or historical versions of a site.
    """
    return _timed_run("wayback", url_or_domain)


def ip_intelligence(target: str) -> dict[str, Any]:
    """Get geolocation, ASN/ISP, PTR, RDAP and passive ports/CVEs from Shodan
    InternetDB for an IP address or a domain.

    This is passive intelligence: it does not scan the target. If you pass a
    domain, it resolves it first.
    """
    return _timed_run("ip_intel", target)


def host_intelligence(target: str) -> dict[str, Any]:
    """Combine DNS, PTR, ASN, RDAP, passive ports/CVEs, CDN detection and HTTP
    posture for a domain, IP or URL.

    Use it when you need a single consolidated host overview. It is heavier than
    the individual tools.
    """
    return _timed_run("host_intel", target)


def email_security(email: str) -> dict[str, Any]:
    """Analyze an email's domain: MX, SPF, DMARC, common DKIM selectors,
    Gravatar profile/avatar, disposable-domain hints and typos.
    """
    return _timed_run("email", email, target_type="email")


def phone_intelligence(phone: str) -> dict[str, Any]:
    """Validate an international phone number and return country, region,
    carrier, timezone and line type. It never returns the subscriber identity
    or private phone data."""
    return _timed_run("phone", phone, target_type="phone")


def file_intelligence(path: str) -> dict[str, Any]:
    """Analyze a local file: hashes, entropy, strings, IOCs, EXIF, PDF, Office/ZIP
    metadata and PE headers. The file is never executed."""
    return _timed_run("file_intel", path, target_type="file")


def pcap_intelligence(path: str) -> dict[str, Any]:
    """Analyze a local classic PCAP: protocols, talkers, DNS, HTTP and TLS SNI.
    It does not replay or download traffic."""
    return _timed_run("pcap_intel", path, target_type="pcap")


def crypto_intelligence(address: str) -> dict[str, Any]:
    """Validate a Bitcoin or Ethereum address locally. No blockchain lookup.

    The module is experimental/unstable: supported formats and validation
    details may change between versions.
    """
    return _timed_run("crypto", address, target_type="crypto")


def darkweb_search(query: str) -> dict[str, Any]:
    """Dark Web search is intentionally unavailable in this build.

    It does not use Tor, does not contact .onion indexes and cannot be enabled.
    Use clear-web OSINT tools instead.
    """
    return _timed_run("darkweb", query, target_type="text", timeout=1)


def username_search(username: str) -> dict[str, Any]:
    """Check a username against dozens of public platforms with per-site method
    and confidence, including Instagram, Minecraft and Roblox APIs.

    A single HTTP 200 is never treated as proof: results are marked as found,
    not found or uncertain. This tool is slow because it checks many sites.
    """
    return _timed_run("username", username, target_type="username", timeout=90)


def web_mentions(username: str) -> dict[str, Any]:
    """Search public web and social mentions for a username, alias or full name.

    Combines live public APIs (GitHub, GitLab, Hacker News, Stack Overflow and
    Mastodon) with direct search links for LinkedIn, X, Instagram, Facebook,
    TikTok, Reddit, Telegram, YouTube and other networks. It does not scrape
    search engines, bypass logins or access private data.
    """
    value = str(username or "").strip()
    target_type = "text" if " " in value else "username"
    return _timed_run("mentions", value, target_type=target_type, timeout=60)


def github_lookup(target: str) -> dict[str, Any]:
    """Look up a GitHub user or an owner/repo pair.

    For users it returns profile, stats, languages, top repos, forks,
    organizations, public emails from events and recent activity. For repos it
    returns stats, forks, contributors and commit emails. Set GITHUB_TOKEN to
    raise the 60 requests/hour anonymous limit.
    """
    return _timed_run("github", target, target_type=_github_target_type(target))


def toolbox(
    action: Literal[
        "defang",
        "refang",
        "base64",
        "jwt",
        "hash",
        "mac",
        "ioc",
        "extract",
        "url_normalize",
        "actions",
    ],
    input: str,
    mode: Literal["auto", "encode", "decode"] = "auto",
) -> dict[str, Any]:
    """Local offline utilities for OSINT data.

    Actions: defang/refang URLs and IOCs, Base64 encode/decode, decode a JWT
    (without verifying its signature), identify and hash a value, resolve a MAC
    OUI vendor, extract IOCs from text, normalize a URL and strip tracking
    parameters. `mode` is only used by the base64 action.
    """
    return _timed_run(
        "toolbox",
        input,
        target_type="text",
        options={"action": action, "input": input, "mode": mode},
    )


def google_dorks(target: str) -> dict[str, Any]:
    """Generate ready-to-use Google, Bing and DuckDuckGo dork queries for a
    domain, URL, email, username, GitHub repo or person name.

    Returns clickable search URLs. It does not scrape search engines.
    """
    return _timed_run("dorks", target)


def investigate(target: str, mode: Literal["fast", "full"] = "fast") -> dict[str, Any]:
    """Run a broad, parallel OSINT sweep over a target and return every module
    result in one response.

    The target type is detected automatically. mode="fast" runs the core
    sources; mode="full" adds subdomains, Wayback and IP intelligence for
    domains. Prefer individual tools when the user asks a focused question;
    use this for an initial overview. Results include status, data, sources and
    warnings per module.
    """
    try:
        target_value = build_target(target)
    except ValidationError as exc:
        return {"ok": False, "error": {"code": "invalid_target", "message": str(exc)}}

    try:
        selected = plan_for(target_value, validate_mode(mode), DEFAULT_REGISTRY)
    except ValidationError as exc:
        return {"ok": False, "error": {"code": "invalid_mode", "message": str(exc)}}

    if not selected:
        return {
            "ok": False,
            "target": target_value.value,
            "target_type": target_value.type.value,
            "error": {
                "code": "no_modules",
                "message": "No modules are compatible with this target.",
            },
        }

    started = time.monotonic()
    results: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=min(6, len(selected))) as pool:
        futures = {
            pool.submit(
                _timed_run,
                name,
                target_value.value,
                target_type=target_value.type.value,
            ): name
            for name in selected
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                results[name] = future.result()
            except Exception as exc:  # noqa: BLE001 - one module must not break the sweep
                results[name] = _error(
                    name,
                    target_value.value,
                    target_value.type.value,
                    "module_error",
                    str(exc),
                )

    ordered = {name: results[name] for name in selected if name in results}
    statuses = [item.get("status", "error") for item in ordered.values()]
    usable = any(status in ("ok", "partial") for status in statuses)
    summary = {
        "modules": len(ordered),
        "ok": statuses.count("ok"),
        "partial": statuses.count("partial"),
        "error": statuses.count("error"),
        "cancelled": statuses.count("cancelled"),
        "duration_ms": int((time.monotonic() - started) * 1000),
    }
    payload: dict[str, Any] = {
        "ok": usable,
        "status": (
            "ok"
            if usable and summary["error"] == 0 and summary["cancelled"] == 0
            else "partial"
            if usable
            else "error"
        ),
        "target": target_value.value,
        "target_type": target_value.type.value,
        "mode": mode,
        "plan": selected,
        "summary": summary,
        "results": ordered,
    }
    investigation = {
        "target": target_value.value,
        "target_type": target_value.type.value,
        "status": payload["status"],
        "mode": mode,
        "created_at": utc_now_iso(),
        "started_at": utc_now_iso(),
        "finished_at": utc_now_iso(),
        "duration_ms": summary["duration_ms"],
        "modules": list(ordered.values()),
    }
    graph = build_graph(investigation)
    timeline = build_timeline(investigation, graph)
    payload["graph"] = graph
    payload["timeline"] = timeline
    payload["report"] = build_report(investigation, graph, timeline)
    if not usable:
        payload["error"] = {
            "code": "no_results",
            "message": "Every module failed or was blocked.",
        }
    return _add_hint(payload)


def list_modules() -> dict[str, Any]:
    """List every registered OSINT module with its label, description, accepted
    target types and default timeout. Use it to discover capabilities or to
    explain the toolkit to the user."""
    modules = []
    for spec in DEFAULT_REGISTRY.all_specs():
        label, description = spec.label, spec.description
        if CURRENT_LANG == "en":
            label, description = MODULE_EN.get(spec.name, (label, description))
        modules.append(
            {
                "name": spec.name,
                "label": label,
                "description": description,
                "target_types": sorted(spec.target_types),
                "timeout": spec.timeout,
                "options": list(spec.options),
                "available": spec.available,
                "unstable": spec.unstable,
                "unavailable_reason": spec.unavailable_reason,
            }
        )
    return {"ok": True, "count": len(modules), "modules": modules}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

TOOL_FUNCTIONS = [
    detect_target,
    dns_lookup,
    whois_lookup,
    subdomain_scan,
    typosquatting_scan,
    tls_certificate,
    http_headers,
    wayback_history,
    ip_intelligence,
    host_intelligence,
    email_security,
    phone_intelligence,
    file_intelligence,
    pcap_intelligence,
    crypto_intelligence,
    darkweb_search,
    username_search,
    web_mentions,
    github_lookup,
    toolbox,
    google_dorks,
    investigate,
    list_modules,
]

MODULE_EN = {
    "dns": ("DNS", "A, AAAA, MX, NS, TXT, SOA, CNAME and CAA records over DNS-over-HTTPS."),
    "dorks": ("Google Dorks", "Prepared queries for domains and people with search-engine links."),
    "email": ("Email Intelligence", "MX, SPF, DMARC, DKIM, Gravatar, disposable domains and typos."),
    "phone": ("Phone Intelligence", "Phone validation, region, carrier, timezone and line type."),
    "file_intel": ("File Intelligence", "Local file hashes, metadata, strings, IOCs, EXIF, PDF, Office and PE."),
    "pcap_intel": ("PCAP Intelligence", "Local PCAP summary, talkers, DNS, HTTP and TLS SNI."),
    "crypto": ("Crypto Intelligence", "Local Bitcoin/Ethereum address validation. Experimental/unstable."),
    "darkweb": ("Dark Web Search", "Visible for reference only. Not usable: no Tor, no .onion indexes, no network access."),
    "github": ("GitHub / Forks", "Profile, repos, organizations, activity, contributors, emails and forks."),
    "host_intel": ("Host Intelligence", "DNS, PTR, ASN, RDAP, passive ports/CVEs, CDN and HTTP posture."),
    "http": ("HTTP analysis", "Status, redirects, headers, cookies, technologies, robots, sitemap and score."),
    "ip_intel": ("IP intelligence", "Geolocation, ASN/ISP, PTR, RDAP and passive ports/CVEs."),
    "paises": ("Countries", "OSINT sources by country. Module in development."),
    "rdap": ("WHOIS / RDAP", "Registrar, dates, statuses, nameservers, contacts and network."),
    "subdomains": ("Subdomains", "Certificate Transparency + DNS dictionary + resolution."),
    "tls": ("TLS certificate", "Issuer, subject, validity, SAN, cipher, version and SHA-256."),
    "toolbox": ("Toolbox", "Defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs and URL normalization."),
    "typosquat": ("Typosquatting and phishing", "Domain permutations, DNS and defensive clone detection."),
    "username": ("Username Intelligence", "50+ platforms with per-site method and confidence."),
    "mentions": ("Web & Social Mentions", "Live public APIs and direct searches for LinkedIn, X, Instagram, Reddit, forums and the web."),
    "wayback": ("Wayback Machine", "First/last capture, count and links to the Internet Archive."),
}


TOOL_DESCRIPTIONS = {
    "en": {
        "detect_target": "Classify a raw target as domain, IP, URL, email, username, GitHub repo or text. No network request.",
        "dns_lookup": "Resolve A, AAAA, MX, NS, TXT, SOA, CNAME and CAA records over DNS-over-HTTPS.",
        "whois_lookup": "Look up RDAP/WHOIS registration data for a domain or IP.",
        "subdomain_scan": "Discover subdomains from Certificate Transparency, CertSpotter, HackerTarget and a DNS dictionary. Slow.",
        "typosquatting_scan": "Generate typosquatting permutations and check which resolve. Set check_http=True for clone detection (slower).",
        "tls_certificate": "Inspect a TLS certificate: issuer, subject, validity, SANs, cipher, version and SHA-256.",
        "http_headers": "Fetch a public page and analyze status, redirects, headers, cookies, technologies, robots, sitemap and security score.",
        "wayback_history": "Query the Internet Archive for first/last capture, count and archived links.",
        "ip_intelligence": "Passive geolocation, ASN/ISP, PTR, RDAP and ports/CVEs for an IP or domain.",
        "host_intelligence": "Consolidated DNS, PTR, ASN, RDAP, passive ports/CVEs, CDN and HTTP posture.",
        "email_security": "Analyze email MX, SPF, DMARC, DKIM, Gravatar, disposable domains and typos.",
        "phone_intelligence": "Validate an international phone number and return country, region, carrier, timezone and line type. No subscriber identity.",
        "file_intelligence": "Analyze a local file: hashes, entropy, strings, IOCs, EXIF, PDF, Office/ZIP and PE metadata. Never executes it.",
        "pcap_intelligence": "Analyze a local classic PCAP: protocols, talkers, DNS, HTTP and TLS SNI. No traffic replay.",
        "crypto_intelligence": "Validate Bitcoin/Ethereum addresses locally. Experimental/unstable. No blockchain, balance or sanctions lookup.",
        "darkweb_search": "Dark Web search is intentionally unavailable: no Tor, no .onion indexes and no network access.",
        "username_search": "Check a username on dozens of platforms with method and confidence. Slow.",
        "web_mentions": "Search live public APIs and direct per-network searches for a username or full name: LinkedIn, X, Instagram, Reddit, GitHub, forums and the web. No login bypass.",
        "github_lookup": "Look up a GitHub user or owner/repo: profile, repos, organizations, activity and forks.",
        "toolbox": "Offline utilities: defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs and URL normalization.",
        "google_dorks": "Generate ready-to-use Google, Bing and DuckDuckGo dork queries.",
        "investigate": "Run a broad parallel OSINT sweep with fast or full mode and return every module result.",
        "list_modules": "List every module, accepted target types, timeout and options.",
    },
    "es": {
        "detect_target": "Clasifica un objetivo como dominio, IP, URL, email, usuario, repo de GitHub o texto. No hace peticiones de red.",
        "dns_lookup": "Resuelve registros A, AAAA, MX, NS, TXT, SOA, CNAME y CAA por DNS-over-HTTPS.",
        "whois_lookup": "Consulta RDAP/WHOIS de un dominio o IP.",
        "subdomain_scan": "Descubre subdominios con Certificate Transparency, CertSpotter, HackerTarget y un diccionario DNS. Es lento.",
        "typosquatting_scan": "Genera permutaciones de typosquatting y comprueba cuáles resuelven. Con check_http=True detecta clones (más lento).",
        "tls_certificate": "Inspecciona un certificado TLS: emisor, sujeto, validez, SAN, cifrado, versión y SHA-256.",
        "http_headers": "Analiza una página pública: estado, redirecciones, cabeceras, cookies, tecnologías, robots, sitemap y score.",
        "wayback_history": "Consulta Internet Archive: primera/última captura, cantidad y enlaces archivados.",
        "ip_intelligence": "Geolocalización, ASN/ISP, PTR, RDAP y puertos/CVEs pasivos de una IP o dominio.",
        "host_intelligence": "Vista consolidada de DNS, PTR, ASN, RDAP, puertos/CVEs pasivos, CDN y postura HTTP.",
        "email_security": "Analiza MX, SPF, DMARC, DKIM, Gravatar, dominios desechables y typos.",
        "phone_intelligence": "Valida un teléfono internacional y devuelve país, región, carrier, zona horaria y tipo de línea. Sin titular.",
        "file_intelligence": "Analiza un archivo local: hashes, entropía, strings, IOCs, EXIF, PDF, Office/ZIP y metadatos PE. Nunca lo ejecuta.",
        "pcap_intelligence": "Analiza un PCAP clásico local: protocolos, talkers, DNS, HTTP y TLS SNI. No reproduce tráfico.",
        "crypto_intelligence": "Valida direcciones Bitcoin/Ethereum localmente. Es inestable/experimental. Sin blockchain, balances ni sanciones.",
        "darkweb_search": "La búsqueda en Dark Web no está disponible: sin Tor, sin índices .onion y sin acceso a red.",
        "username_search": "Comprueba un usuario en decenas de plataformas con método y confianza. Es lento.",
        "web_mentions": "Busca menciones en APIs públicas y búsquedas por red para un alias o nombre completo: LinkedIn, X, Instagram, Reddit, GitHub, foros y web. Sin evadir logins.",
        "github_lookup": "Consulta un usuario o owner/repo de GitHub: perfil, repos, organizaciones, actividad y forks.",
        "toolbox": "Utilidades locales: defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs y normalización de URL.",
        "google_dorks": "Genera consultas de dorks listas para Google, Bing y DuckDuckGo.",
        "investigate": "Ejecuta un barrido OSINT amplio en paralelo (fast o full) y devuelve todos los resultados.",
        "list_modules": "Lista todos los módulos, tipos de objetivo, timeout y opciones.",
    },
}


def build_server(lang: str | None = None) -> MCPServer:
    """Create a server with every tool registered in the requested language."""
    global CURRENT_LANG
    CURRENT_LANG = _normalize_lang(lang)
    try:
        server = MCPServer(
            name=_server_name(),
            instructions=INSTRUCTIONS[CURRENT_LANG],
            version=APP_VERSION,
        )
    except TypeError:  # pragma: no cover - MCP 1.x has no version argument
        server = MCPServer(
            name=_server_name(),
            instructions=INSTRUCTIONS[CURRENT_LANG],
        )
    for function in TOOL_FUNCTIONS:
        server.add_tool(
            function,
            name=function.__name__,
            description=TOOL_DESCRIPTIONS[CURRENT_LANG][function.__name__],
        )
    return server


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docket-mcp",
        description=f"{APP_NAME} · MCP server for AI agents",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "sse", "streamable-http"),
        default="stdio",
        help="MCP transport (default: stdio).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host for sse/streamable-http.")
    parser.add_argument("--port", type=int, default=8766, help="HTTP port for sse/streamable-http.")
    parser.add_argument(
        "--lang",
        choices=("es", "en"),
        default=None,
        help="Language for the MCP instructions and tool descriptions (default: DOCKET_MCP_LANG or en).",
    )
    parser.add_argument("--version", action="store_true", help="Print the version and exit.")
    parser.add_argument("--list-tools", action="store_true", help="Print the MCP tool catalog and exit.")
    parser.add_argument(
        "--list-modules",
        action="store_true",
        help="Print the OSINT module catalog and exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.version:
        print(f"{APP_NAME} MCP {APP_VERSION}")
        return 0

    global CURRENT_LANG
    CURRENT_LANG = _normalize_lang(args.lang)
    if args.list_tools:
        print(
            json.dumps(
                [
                    {
                        "name": function.__name__,
                        "description": TOOL_DESCRIPTIONS[CURRENT_LANG][function.__name__],
                    }
                    for function in TOOL_FUNCTIONS
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.list_modules:
        modules = []
        for spec in DEFAULT_REGISTRY.all_specs():
            label, description = spec.label, spec.description
            if CURRENT_LANG == "en":
                label, description = MODULE_EN.get(spec.name, (label, description))
            modules.append(
                {
                    "name": spec.name,
                    "label": label,
                    "description": description,
                    "target_types": sorted(spec.target_types),
                    "available": spec.available,
                    "unstable": spec.unstable,
                    "unavailable_reason": spec.unavailable_reason,
                }
            )
        print(json.dumps(modules, ensure_ascii=False, indent=2))
        return 0

    server = build_server(args.lang)
    if args.transport == "stdio":
        server.run("stdio")
    else:
        server.run(args.transport, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
