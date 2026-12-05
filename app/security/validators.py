"""Validadores estrictos para entradas OSINT."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import phonenumbers

from ..core.errors import ValidationError

_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)(?:[a-z0-9-]{1,63}(?<!-)\.)+"
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$"
)
_LABEL_RE = re.compile(r"^[a-z0-9-]{1,63}$")
_EMAIL_LOCAL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_GITHUB_USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def strip_control(value: str) -> str:
    return _CONTROL_RE.sub("", value)


def normalize_domain(value: str) -> str:
    raw = strip_control(str(value or "")).strip()
    if not raw:
        raise ValidationError("El dominio está vacío.")
    if "://" in raw:
        raw = urlsplit(raw).hostname or ""
    raw = raw.split("/")[0].split("?")[0].split("#")[0].strip().lower().rstrip(".")
    if not raw:
        raise ValidationError("Dominio inválido.")
    try:
        raw = raw.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValidationError("El dominio contiene caracteres no válidos.") from exc
    if ".." in raw or not _DOMAIN_RE.match(raw):
        raise ValidationError(f"Dominio inválido: {raw}")
    for label in raw.split("."):
        if not _LABEL_RE.match(label):
            raise ValidationError(f"Etiqueta de dominio inválida: {label}")
    return raw


def normalize_ip(value: str) -> str:
    raw = strip_control(str(value or "")).strip().strip("[]")
    if "%" in raw:
        raise ValidationError("No se admiten direcciones IPv6 con scope.")
    try:
        address = ipaddress.ip_address(raw)
    except ValueError as exc:
        raise ValidationError(f"Dirección IP inválida: {raw}") from exc
    return address.compressed


def normalize_phone(value: str) -> str:
    raw = strip_control(str(value or "")).strip()
    if not raw or len(raw) > 40:
        raise ValidationError("Teléfono inválido.")
    candidate = raw
    if candidate.startswith("00"):
        candidate = "+" + candidate[2:]
    try:
        number = phonenumbers.parse(candidate, None)
    except phonenumbers.NumberParseException as exc:
        raise ValidationError("Usá formato internacional, por ejemplo +5491112345678.") from exc
    if not phonenumbers.is_possible_number(number):
        raise ValidationError("El teléfono no parece válido.")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def is_phone(value: str) -> bool:
    try:
        normalize_phone(value)
        return True
    except ValidationError:
        return False


def looks_like_phone(value: str) -> bool:
    raw = strip_control(str(value or "")).strip()
    digits = sum(char.isdigit() for char in raw)
    if digits < 7 or digits > 15:
        return False
    return raw.startswith("+") or any(char in raw for char in " ()-.")


def is_ip(value: str) -> bool:
    try:
        normalize_ip(value)
        return True
    except ValidationError:
        return False


def normalize_host(value: str) -> str:
    raw = strip_control(str(value or "")).strip().strip("[]")
    if not raw:
        raise ValidationError("El host está vacío.")
    if is_ip(raw):
        return normalize_ip(raw)
    return normalize_domain(raw)


def parse_port(value: int | str | None, default: int = 443) -> int:
    if value is None or value == "":
        return default
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("El puerto debe ser un número.") from exc
    if not 1 <= port <= 65535:
        raise ValidationError("El puerto debe estar entre 1 y 65535.")
    return port


def normalize_url(value: str) -> str:
    raw = strip_control(str(value or "")).strip()
    if not raw:
        raise ValidationError("La URL está vacía.")
    if any(char.isspace() for char in raw):
        raise ValidationError("La URL contiene espacios sin codificar.")
    if len(raw) > 2048:
        raise ValidationError("La URL es demasiado larga.")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        raw = "https://" + raw

    parsed = urlsplit(raw)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValidationError("Solo se admiten URLs http y https.")
    if parsed.username or parsed.password:
        raise ValidationError("No se admiten credenciales embebidas en la URL.")
    if not parsed.hostname:
        raise ValidationError("La URL no tiene host.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValidationError("Puerto de URL inválido.") from exc
    if port is not None:
        parse_port(port)

    host = parsed.hostname.strip().lower().rstrip(".")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValidationError("Host de URL inválido.") from exc

    if is_ip(host):
        host = normalize_ip(host)
    else:
        host = normalize_domain(host)

    if ":" in host:
        netloc = f"[{host}]"
    else:
        netloc = host
    if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc += f":{port}"

    path = parsed.path or "/"
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def normalize_email(value: str) -> str:
    raw = strip_control(str(value or "")).strip()
    if not raw or len(raw) > 254 or raw.count("@") != 1:
        raise ValidationError("Email inválido.")
    local, domain = raw.rsplit("@", 1)
    if not _EMAIL_LOCAL_RE.match(local) or local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValidationError("La parte local del email no es válida.")
    return f"{local.lower()}@{normalize_domain(domain)}"


def normalize_username(value: str) -> str:
    raw = strip_control(str(value or "")).strip().lstrip("@")
    if not raw or not _USERNAME_RE.match(raw):
        raise ValidationError("Usuario inválido (1-64 caracteres: letras, números, punto, guion o guion bajo).")
    return raw


def normalize_github_username(value: str) -> str:
    raw = strip_control(str(value or "")).strip().lstrip("@")
    if not _GITHUB_USER_RE.match(raw) or "--" in raw:
        raise ValidationError("Nombre de usuario de GitHub inválido.")
    return raw


def normalize_github_repo(value: str) -> str:
    raw = strip_control(str(value or "")).strip().strip("/")
    if raw.count("/") != 1:
        raise ValidationError("El repositorio debe tener el formato propietario/repositorio.")
    owner, repo = raw.split("/", 1)
    owner = normalize_github_username(owner)
    if repo in (".", "..") or not _REPO_NAME_RE.match(repo):
        raise ValidationError("Nombre de repositorio inválido.")
    return f"{owner}/{repo}"


def clean_text(value: str, *, max_length: int = 200_000) -> str:
    text = strip_control(str(value or "")).replace("\r\n", "\n").replace("\r", "\n")
    if len(text) > max_length:
        text = text[:max_length]
    return text


_CRYPTO_RE = re.compile(
    r"^(?:0x[0-9a-fA-F]{40}|(?:bc|tb)1[02-9ac-hj-np-z]{11,71}|[13][1-9A-HJ-NP-Za-km-z]{25,34})$"
)


def normalize_crypto(value: str) -> str:
    raw = strip_control(str(value or "")).strip()
    if not _CRYPTO_RE.match(raw):
        raise ValidationError("Dirección crypto inválida (Bitcoin o Ethereum).")
    return raw


def normalize_local_file(value: str) -> str:
    raw = strip_control(str(value or "")).strip().strip('"')
    if not raw:
        raise ValidationError("Falta la ruta del archivo.")
    path = Path(raw).expanduser()
    try:
        path = path.resolve()
    except OSError as exc:
        raise ValidationError("Ruta de archivo inválida.") from exc
    if not path.is_file():
        raise ValidationError(f"No existe el archivo: {path}")
    if path.stat().st_size > 200_000_000:
        raise ValidationError("El archivo supera el límite local de 200 MB.")
    return str(path)


def normalize_pcap_file(value: str) -> str:
    path = normalize_local_file(value)
    suffixes = "".join(Path(path).suffixes).lower()
    if not (suffixes.endswith(".pcap") or suffixes.endswith(".pcapng")):
        raise ValidationError("Se esperaba un archivo .pcap o .pcapng.")
    return path


def is_loopback_host(host: str) -> bool:
    value = (host or "").strip().lower()
    if value in ("localhost", "::1", "127.0.0.1"):
        return True
    if value.startswith("127."):
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False
