"""Planificación de módulos según el tipo de objetivo y la profundidad."""

from __future__ import annotations

from ..core.errors import ValidationError
from ..security.targets import Target, TargetType
from .registry import ModuleRegistry

PLANS: dict[str, dict[str, tuple[str, ...]]] = {
    TargetType.DOMAIN.value: {
        "fast": ("dns", "rdap", "tls", "http"),
        "full": ("dns", "rdap", "tls", "http", "subdomains", "wayback", "ip_intel", "dorks"),
    },
    TargetType.IP.value: {
        "fast": ("ip_intel", "rdap"),
        "full": ("ip_intel", "rdap"),
    },
    TargetType.EMAIL.value: {
        "fast": ("email",),
        "full": ("email", "dorks"),
    },
    TargetType.PHONE.value: {
        "fast": ("phone",),
        "full": ("phone", "dorks"),
    },
    TargetType.CRYPTO.value: {
        "fast": ("crypto",),
        "full": ("crypto", "dorks"),
    },
    TargetType.FILE.value: {
        "fast": ("file_intel",),
        "full": ("file_intel",),
    },
    TargetType.PCAP.value: {
        "fast": ("pcap_intel",),
        "full": ("pcap_intel",),
    },
    TargetType.URL.value: {
        "fast": ("http", "tls"),
        "full": ("http", "tls", "wayback", "dorks"),
    },
    TargetType.GITHUB_REPO.value: {
        "fast": ("github",),
        "full": ("github", "dorks"),
    },
    TargetType.USERNAME.value: {
        "fast": ("username", "github", "mentions"),
        "full": ("username", "github", "mentions", "dorks"),
    },
    TargetType.TEXT.value: {
        "fast": ("mentions", "dorks"),
        "full": ("mentions", "dorks"),
    },
}

TEXT_MENTIONS_MAX_CHARS = 120
TEXT_MENTIONS_MAX_WORDS = 12


def _text_can_use_mentions(target: Target) -> bool:
    value = str(target.value or "").strip()
    return bool(value) and len(value) <= TEXT_MENTIONS_MAX_CHARS and len(value.split()) <= TEXT_MENTIONS_MAX_WORDS

VALID_MODES = frozenset({"fast", "full"})


def validate_mode(mode: str) -> str:
    value = (mode or "fast").strip().lower()
    if value not in VALID_MODES:
        raise ValidationError("La modalidad debe ser 'fast' o 'full'.")
    return value


def plan_for(target: Target, mode: str, registry: ModuleRegistry) -> list[str]:
    mode = validate_mode(mode)
    candidates = PLANS.get(target.type.value, {}).get(mode, ())
    if target.type is TargetType.TEXT and not _text_can_use_mentions(target):
        candidates = tuple(name for name in candidates if name != "mentions")
    result: list[str] = []
    for name in candidates:
        spec = registry.get(name)
        if spec and spec.available and target.type.value in spec.target_types:
            result.append(name)
    return result


def plan_for_modules(
    target: Target,
    modules: list[str],
    registry: ModuleRegistry,
) -> tuple[list[str], list[dict[str, str]]]:
    accepted: list[str] = []
    rejected: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw_name in modules:
        name = str(raw_name or "").strip().lower()
        if not name:
            continue
        if name in seen:
            continue
        seen.add(name)
        spec = registry.get(name)
        if spec is None:
            rejected.append({"module": name, "reason": "unknown_module"})
            continue
        if not spec.available:
            rejected.append({"module": name, "reason": "module_unavailable"})
            continue
        if target.type.value not in spec.target_types:
            rejected.append({"module": name, "reason": "incompatible_target"})
            continue
        accepted.append(name)
    return accepted, rejected
