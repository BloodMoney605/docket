"""Caja de herramientas local para datos OSINT."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import re
import urllib.parse
from datetime import datetime, timezone

from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from ...security.validators import normalize_url

OUI_VENDORS = {
    "00:00:0C": "Cisco",
    "00:0C:29": "VMware",
    "00:1A:11": "Google",
    "00:1B:63": "Apple",
    "00:1E:C2": "Apple",
    "00:25:00": "Apple",
    "3C:07:54": "Apple",
    "00:50:56": "VMware",
    "00:15:5D": "Microsoft (Hyper-V)",
    "08:00:27": "PCS Systemtechnik / VirtualBox",
    "52:54:00": "QEMU / KVM",
    "DC:A6:32": "Raspberry Pi",
    "B8:27:EB": "Raspberry Pi",
    "00:17:88": "Philips Hue",
}

TLD = (
    "com|net|org|edu|gov|mil|int|io|co|ai|app|dev|me|info|biz|xyz|online|site|"
    "tech|cloud|store|shop|blog|news|live|pro|top|link|click|ru|cn|br|ar|mx|es|"
    "uk|de|fr|it|nl|se|no|fi|pl|jp|kr|in|au|ca|ch|at|be|pt|gr|tr|ir|il|za|ng|ke"
)
IOC_PATTERNS = {
    "url": re.compile(r"https?://[^\s<>\"'\]\)]+", re.I),
    "ipv4": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "ipv6": re.compile(r"\b(?:[A-Fa-f0-9]{1,4}:){2,7}[A-Fa-f0-9]{1,4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "cve": re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I),
    "attack": re.compile(r"\bT\d{4}(?:\.\d{3})?\b"),
    "md5": re.compile(r"\b[a-fA-F0-9]{32}\b"),
    "sha1": re.compile(r"\b[a-fA-F0-9]{40}\b"),
    "sha256": re.compile(r"\b[a-fA-F0-9]{64}\b"),
    "btc": re.compile(r"\b(?:bc1[a-z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b"),
    "domain": re.compile(rf"\b(?:[a-z0-9](?:[a-z0-9-]{{0,61}}[a-z0-9])?\.)+(?:{TLD})\b", re.I),
}


def _defang(text: str) -> str:
    return (
        text.replace("https://", "hxxps://")
        .replace("http://", "hxxp://")
        .replace(".", "[.]")
        .replace("@", "[@]")
    )


def _refang(text: str) -> str:
    for original, replacement in (
        ("hxxps://", "https://"),
        ("hxxp://", "http://"),
        ("[://]", "://"),
        ("[.]", "."),
        ("(.)", "."),
        ("[dot]", "."),
        ("[@]", "@"),
        ("[at]", "@"),
    ):
        text = text.replace(original, replacement)
    return text


def _b64decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _jwt(text: str) -> dict:
    parts = text.strip().split(".")
    if len(parts) < 2:
        raise ValueError("El texto no parece un JWT (faltan segmentos).")
    try:
        header = json.loads(_b64decode(parts[0]))
        payload = json.loads(_b64decode(parts[1]))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"No se pudo decodificar el JWT: {exc}") from exc
    warnings = []
    alg = str(header.get("alg", "")).lower()
    if alg == "none":
        warnings.append("CRÍTICO: alg=none permite falsificar tokens sin firma.")
    elif alg.startswith("hs"):
        warnings.append("Firma simétrica (HS*): si el secreto es débil, es crackeable offline.")
    if "exp" in payload:
        try:
            if float(payload["exp"]) < datetime.now(timezone.utc).timestamp():
                warnings.append("El token está vencido (exp en el pasado).")
        except (TypeError, ValueError):
            warnings.append("Campo exp con formato inválido.")
    else:
        warnings.append("Sin claim exp: el token no expira.")
    if "iss" not in payload:
        warnings.append("Sin claim iss (emisor).")
    if "aud" not in payload:
        warnings.append("Sin claim aud (audiencia).")
    if header.get("kid"):
        warnings.append("Tiene 'kid': revisa si es inyectable.")
    return {
        "header": header,
        "payload": payload,
        "algorithm": header.get("alg", ""),
        "signature_present": len(parts) == 3 and bool(parts[2]),
        "warnings": warnings,
        "note": "Decodificación, no validación criptográfica.",
    }


HASH_PATTERNS = [
    (32, "MD5 / NTLM / MD4"),
    (40, "SHA-1"),
    (56, "SHA-224"),
    (64, "SHA-256"),
    (96, "SHA-384"),
    (128, "SHA-512"),
]


def _hash(text: str) -> dict:
    raw = text.strip()
    detected = ""
    if re.fullmatch(r"[a-fA-F0-9]{32,128}", raw):
        detected = next((label for length, label in HASH_PATTERNS if len(raw) == length), "")
    elif raw.startswith(("$2a$", "$2b$", "$2y$")):
        detected = "bcrypt"
    elif raw.startswith("$argon2"):
        detected = "Argon2"
    elif raw.startswith("$6$"):
        detected = "SHA-512 crypt"
    elif raw.startswith("$1$"):
        detected = "MD5 crypt"
    data = text.encode("utf-8")
    return {
        "detected": detected,
        "length": len(raw),
        "hashes": {
            "md5": hashlib.md5(data).hexdigest(),
            "sha1": hashlib.sha1(data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
    }


def _base64(text: str, mode: str) -> dict:
    if mode == "encode":
        return {"mode": "encode", "output": base64.b64encode(text.encode()).decode()}
    if mode == "decode":
        try:
            return {"mode": "decode", "output": base64.b64decode(text + "=" * (-len(text) % 4)).decode("utf-8")}
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Base64 inválido: {exc}") from exc

    stripped = "".join(text.split())
    decoded = None
    if re.fullmatch(r"[A-Za-z0-9+/=_-]{8,}", stripped):
        try:
            padded = stripped + "=" * (-len(stripped) % 4)
            raw = base64.urlsafe_b64decode(padded) if ("-" in stripped or "_" in stripped) else base64.b64decode(padded)
            candidate = raw.decode("utf-8")
            if candidate.isprintable() or "\n" in candidate:
                decoded = candidate
        except Exception:  # noqa: BLE001
            decoded = None
    return {
        "mode": "decode" if decoded is not None else "encode",
        "output": decoded if decoded is not None else base64.b64encode(text.encode()).decode(),
    }


def _mac(ctx: ModuleContext, text: str) -> tuple[dict, list[Source]]:
    clean = re.sub(r"[^0-9A-Fa-f]", "", text)
    if len(clean) != 12:
        raise ValueError("MAC inválida: se esperan 12 dígitos hexadecimales.")
    normalized = ":".join(clean[i : i + 2] for i in range(0, 12, 2)).upper()
    oui = normalized[:8]
    vendor = OUI_VENDORS.get(oui, "")
    source = "tabla local" if vendor else ""
    sources: list[Source] = []
    if not vendor:
        try:
            response = ctx.client.fetch(
                f"https://api.macvendors.com/{normalized}",
                timeout=ctx.request_timeout(10),
                cancel=ctx.cancel,
                max_bytes=2048,
            )
            if response.status == 200:
                vendor = response.text.strip()
                source = "api.macvendors.com"
                sources.append(Source(name="macvendors", url="https://api.macvendors.com/"))
        except CancelledError:
            raise
        except Exception:  # noqa: BLE001
            pass
    return {
        "mac": normalized,
        "oui": oui,
        "vendor": vendor,
        "source": source,
        "note": "" if vendor else "Fabricante no encontrado.",
    }, sources


def _iocs(text: str, only: set[str] | None = None) -> dict:
    items = []
    seen = set()
    counts: dict[str, int] = {}

    def add(kind: str, value: str):
        key = (kind, value.lower())
        if key in seen:
            return
        if only and kind not in only:
            return
        seen.add(key)
        items.append({"type": kind, "value": value, "defanged": _defang(value)})
        counts[kind] = counts.get(kind, 0) + 1

    for match in IOC_PATTERNS["url"].finditer(text):
        add("url", match.group(0).rstrip(".,;)"))
    for kind in ("ipv4", "ipv6"):
        for match in IOC_PATTERNS[kind].finditer(text):
            try:
                ipaddress.ip_address(match.group(0))
                add(kind, match.group(0))
            except ValueError:
                pass
    for kind in ("email", "cve", "attack", "md5", "sha1", "sha256", "btc"):
        for match in IOC_PATTERNS[kind].finditer(text):
            add(kind, match.group(0))
    url_blob = " ".join(item["value"] for item in items if item["type"] == "url").lower()
    email_blob = " ".join(item["value"] for item in items if item["type"] == "email").lower()
    for match in IOC_PATTERNS["domain"].finditer(text):
        domain = match.group(0).lower()
        if domain in url_blob or domain in email_blob:
            continue
        add("domain", domain)
    return {"counts": counts, "total": len(items), "items": items}


def _url_normalize(text: str) -> dict:
    normalized = normalize_url(text.strip())
    parsed = urllib.parse.urlsplit(normalized)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    removed = [key for key, _ in query if key.lower().startswith("utm_") or key.lower() in ("fbclid", "gclid", "mc_cid", "mc_eid")]
    kept = sorted((key, value) for key, value in query if key not in removed)
    rebuilt = urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(kept), "")
    )
    return {
        "normalized": rebuilt,
        "original": text.strip(),
        "removed_params": sorted(set(removed)),
        "query_params": [{"key": key, "value": value} for key, value in kept],
    }


@register_module(
    name="toolbox",
    label="Caja de herramientas",
    description="Defang, Base64, JWT, hashes, MAC/OUI, IOCs, normalización de URL y extracción.",
    target_types={"text"},
    timeout=30,
    options=("action", "input", "mode"),
)
def run(ctx: ModuleContext) -> ModuleResult:
    action = str(ctx.options.get("action") or "defang").lower()
    text = str(ctx.options.get("input") or ctx.target.value)
    sources: list[Source] = []
    try:
        if action == "defang":
            data = {"output": _defang(text)}
        elif action == "refang":
            data = {"output": _refang(text)}
        elif action == "base64":
            data = _base64(text, str(ctx.options.get("mode") or "auto"))
        elif action == "jwt":
            data = _jwt(text)
        elif action == "hash":
            data = _hash(text)
        elif action == "mac":
            data, sources = _mac(ctx, text)
        elif action == "ioc":
            data = _iocs(text)
        elif action == "extract":
            data = _iocs(text, only={"domain", "ipv4", "ipv6", "email"})
        elif action == "url_normalize":
            data = _url_normalize(text)
        elif action == "actions":
            data = {
                "actions": [
                    "defang", "refang", "base64", "jwt", "hash", "mac", "ioc",
                    "extract", "url_normalize",
                ]
            }
        else:
            raise ValueError(f"Acción desconocida: {action}")
    except ValueError as exc:
        return ModuleResult.failure(
            module="toolbox",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="invalid_input",
            message=str(exc),
        )
    return ModuleResult.ok(
        module="toolbox",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={"action": action, **data},
        sources=sources,
    )
