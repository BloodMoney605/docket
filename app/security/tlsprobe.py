"""Inspección TLS con validación SSRF y conexión fijada por IP."""

from __future__ import annotations

import hashlib
import socket
import ssl
from datetime import datetime, timezone
from urllib.parse import urlsplit

from ..core.errors import SecurityError, UpstreamError
from .net import resolve_public_ips
from .validators import is_ip


def _name(parts) -> dict[str, str]:
    out: dict[str, str] = {}
    for group in parts or ():
        for key, value in group:
            out[key] = value
    return out


def _parse_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromtimestamp(ssl.cert_time_to_seconds(value), tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def _inspect(host: str, ip: str, port: int, timeout: float, verify: bool) -> dict:
    context = ssl.create_default_context()
    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    sock = socket.create_connection((ip, port), timeout=timeout)
    try:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            cert = tls.getpeercert() or {}
            der = tls.getpeercert(binary_form=True) or b""
            cipher = tls.cipher() or ("", "", 0)
            version = tls.version() or ""
            return {"cert": cert, "der": der, "cipher": cipher, "version": version}
    finally:
        try:
            sock.close()
        except OSError:
            pass


def probe(host: str, port: int = 443, timeout: float = 12.0) -> dict:
    if is_ip(host):
        target_host = host
    else:
        target_host = host.rstrip(".").lower()
    ips = resolve_public_ips(target_host, port, False)
    verified = True
    verification_error = ""
    last_error = ""

    info = None
    for ip in ips:
        try:
            info = _inspect(target_host, ip, port, timeout, verify=True)
            break
        except ssl.SSLCertVerificationError as exc:
            verification_error = str(exc)
            verified = False
            try:
                info = _inspect(target_host, ip, port, timeout, verify=False)
                break
            except (OSError, ssl.SSLError) as inner:
                last_error = f"{type(inner).__name__}: {inner}"
        except (socket.timeout, TimeoutError):
            last_error = "tiempo de espera agotado"
        except (OSError, ssl.SSLError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"

    if info is None:
        raise UpstreamError(f"No se pudo inspeccionar TLS en {target_host}:{port} ({last_error or 'sin conexión'}).")

    cert = info["cert"]
    subject = _name(cert.get("subject"))
    issuer = _name(cert.get("issuer"))
    not_before = _parse_time(cert.get("notBefore", ""))
    not_after = _parse_time(cert.get("notAfter", ""))
    now = datetime.now(timezone.utc)
    days_left = (not_after - now).days if not_after else None
    san = sorted(
        {
            value
            for kind, value in cert.get("subjectAltName") or ()
            if str(kind).lower() == "dns"
        }
    )
    warnings: list[str] = []
    if not verified:
        warnings.append("La cadena de certificado no se pudo verificar.")
    if days_left is not None and days_left < 0:
        warnings.append("El certificado está vencido.")
    elif days_left is not None and days_left <= 30:
        warnings.append(f"El certificado vence en {days_left} días.")
    if info["version"] in ("TLSv1", "TLSv1.1", "SSLv3", "SSLv2"):
        warnings.append(f"Versión TLS obsoleta: {info['version']}.")

    cipher_name, cipher_protocol, cipher_bits = info["cipher"]
    return {
        "host": target_host,
        "port": port,
        "verified": verified,
        "verification_error": verification_error,
        "subject": subject,
        "issuer": issuer,
        "common_name": subject.get("commonName", ""),
        "organization": subject.get("organizationName", ""),
        "san": san,
        "not_before": not_before.isoformat() if not_before else "",
        "not_after": not_after.isoformat() if not_after else "",
        "days_left": days_left,
        "serial": cert.get("serialNumber", ""),
        "version": cert.get("version", ""),
        "tls_version": info["version"],
        "cipher": {
            "name": cipher_name,
            "protocol": cipher_protocol,
            "bits": cipher_bits,
        },
        "sha256": hashlib.sha256(info["der"]).hexdigest() if info["der"] else "",
        "warnings": warnings,
    }


def host_from_target(value: str) -> str:
    if "://" in value:
        host = urlsplit(value).hostname or ""
    else:
        host = value.split("/")[0]
    if not host:
        raise SecurityError("No se pudo determinar el host para TLS.")
    return host
