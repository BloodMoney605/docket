"""Detección y normalización del tipo de objetivo."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import urlsplit

from ..core.errors import ValidationError
from .validators import (
    clean_text,
    is_ip,
    normalize_crypto,
    normalize_domain,
    normalize_email,
    normalize_github_repo,
    normalize_github_username,
    normalize_ip,
    normalize_local_file,
    normalize_pcap_file,
    normalize_phone,
    normalize_url,
    normalize_username,
    looks_like_phone,
    strip_control,
)

_GITHUB_HOSTS = {"github.com", "www.github.com"}
_GITHUB_RESERVED = {
    "about", "account", "apps", "collections", "contact", "customer-stories",
    "dashboard", "enterprise", "events", "explore", "features", "issues",
    "join", "login", "logout", "marketplace", "new", "notifications", "orgs",
    "pulls", "pricing", "search", "security", "settings", "site", "sponsors",
    "topics", "trending", "users",
}


class TargetType(str, Enum):
    URL = "url"
    EMAIL = "email"
    PHONE = "phone"
    CRYPTO = "crypto"
    FILE = "file"
    PCAP = "pcap"
    IP = "ip"
    DOMAIN = "domain"
    GITHUB_REPO = "github_repo"
    USERNAME = "username"
    TEXT = "text"


@dataclass(frozen=True)
class Target:
    raw: str
    value: str
    type: TargetType

    @property
    def type_value(self) -> str:
        return self.type.value


def _github_target(raw: str, value: str) -> Target | None:
    candidate = value.strip()
    if "://" in candidate:
        parsed = urlsplit(candidate)
        if (parsed.hostname or "").lower() not in _GITHUB_HOSTS:
            return None
        parts = [part for part in parsed.path.split("/") if part]
    else:
        stripped = re.sub(r"^(www\.)?github\.com/", "", candidate, flags=re.I)
        if stripped == candidate:
            return None
        parts = [part for part in stripped.split("/") if part]

    if not parts or parts[0].lower() in _GITHUB_RESERVED:
        return None
    if len(parts) == 1:
        try:
            user = normalize_github_username(parts[0])
        except ValidationError:
            return None
        return Target(raw=raw, value=user, type=TargetType.USERNAME)
    if len(parts) >= 2:
        try:
            repo = normalize_github_repo(f"{parts[0]}/{parts[1]}")
        except ValidationError:
            return None
        return Target(raw=raw, value=repo, type=TargetType.GITHUB_REPO)
    return None


def detect_target(value: str) -> Target:
    raw = str(value or "").strip()
    if not raw:
        raise ValidationError("Introduce un objetivo.")
    if len(raw) > 2048:
        raise ValidationError("El objetivo es demasiado largo.")
    text = strip_control(raw).strip()
    if not text:
        raise ValidationError("El objetivo no contiene caracteres utilizables.")

    lowered = text.lower()
    if text.startswith("@"):
        return Target(raw=raw, value=normalize_username(text), type=TargetType.USERNAME)

    if re.match(r"^(www\.)?github\.com/", lowered):
        github = _github_target(raw, text)
        if github:
            return github

    if lowered.startswith("http://") or lowered.startswith("https://"):
        github = _github_target(raw, text)
        if github:
            return github
        return Target(raw=raw, value=normalize_url(text), type=TargetType.URL)

    if "@" in text and text.count("@") == 1:
        return Target(raw=raw, value=normalize_email(text), type=TargetType.EMAIL)

    try:
        crypto = normalize_crypto(text)
        return Target(raw=raw, value=crypto, type=TargetType.CRYPTO)
    except ValidationError:
        pass

    try:
        candidate_path = Path(text).expanduser()
        if candidate_path.is_file():
            suffix = "".join(candidate_path.suffixes).lower()
            if suffix.endswith(".pcap") or suffix.endswith(".pcapng"):
                return Target(raw=raw, value=normalize_pcap_file(text), type=TargetType.PCAP)
            return Target(raw=raw, value=normalize_local_file(text), type=TargetType.FILE)
    except OSError:
        pass

    if is_ip(text):
        return Target(raw=raw, value=normalize_ip(text), type=TargetType.IP)

    if looks_like_phone(text):
        try:
            return Target(raw=raw, value=normalize_phone(text), type=TargetType.PHONE)
        except ValidationError:
            pass

    if any(char.isspace() for char in text):
        if not re.fullmatch(r"[^\s][\w .'’\-]{0,199}", text, re.UNICODE):
            raise ValidationError("El texto contiene caracteres no válidos.")
        return Target(raw=raw, value=clean_text(text, max_length=500).strip(), type=TargetType.TEXT)

    if "/" in text:
        return Target(raw=raw, value=normalize_github_repo(text), type=TargetType.GITHUB_REPO)

    if "." in text:
        return Target(raw=raw, value=normalize_domain(text), type=TargetType.DOMAIN)

    return Target(raw=raw, value=normalize_username(text), type=TargetType.USERNAME)


def build_target(value: str, target_type: str | TargetType | None = None) -> Target:
    """Construye un objetivo con un tipo explícito (para módulos manuales)."""
    raw = str(value or "")
    if target_type is None:
        return detect_target(raw)
    try:
        kind = target_type if isinstance(target_type, TargetType) else TargetType(str(target_type))
    except ValueError as exc:
        raise ValidationError(f"Tipo de objetivo desconocido: {target_type}") from exc

    if kind is TargetType.TEXT:
        text = clean_text(raw, max_length=50_000).strip()
        if not text:
            raise ValidationError("El texto está vacío.")
        return Target(raw=raw, value=text, type=TargetType.TEXT)
    if kind is TargetType.DOMAIN:
        return Target(raw=raw, value=normalize_domain(raw), type=kind)
    if kind is TargetType.IP:
        return Target(raw=raw, value=normalize_ip(raw), type=kind)
    if kind is TargetType.EMAIL:
        return Target(raw=raw, value=normalize_email(raw), type=kind)
    if kind is TargetType.PHONE:
        return Target(raw=raw, value=normalize_phone(raw), type=kind)
    if kind is TargetType.CRYPTO:
        return Target(raw=raw, value=normalize_crypto(raw), type=kind)
    if kind is TargetType.FILE:
        return Target(raw=raw, value=normalize_local_file(raw), type=kind)
    if kind is TargetType.PCAP:
        return Target(raw=raw, value=normalize_pcap_file(raw), type=kind)
    if kind is TargetType.URL:
        return Target(raw=raw, value=normalize_url(raw), type=kind)
    if kind is TargetType.USERNAME:
        return Target(raw=raw, value=normalize_username(raw), type=kind)
    if kind is TargetType.GITHUB_REPO:
        return Target(raw=raw, value=normalize_github_repo(raw), type=kind)
    raise ValidationError(f"Tipo de objetivo no soportado: {kind.value}")
