"""Esquema común de resultados para todos los módulos."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

RESULT_SCHEMA_VERSION = 1
VALID_STATUSES = frozenset({"ok", "partial", "error", "cancelled"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat(timespec="seconds")


@dataclass
class Source:
    name: str
    url: str = ""
    retrieved_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "url": self.url, "retrieved_at": self.retrieved_at}


@dataclass
class ModuleResult:
    module: str
    target: str
    target_type: str
    status: str = "ok"
    started_at: str = field(default_factory=utc_now_iso)
    finished_at: str = field(default_factory=utc_now_iso)
    duration_ms: int = 0
    sources: list[Source] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)
    schema_version: int = RESULT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.status not in VALID_STATUSES:
            raise ValueError(f"Estado de resultado inválido: {self.status}")
        if not isinstance(self.data, dict):
            raise TypeError("ModuleResult.data debe ser un objeto.")
        self.warnings = [str(item) for item in self.warnings]
        self.errors = [
            {"code": str(item.get("code", "error")), "message": str(item.get("message", ""))}
            for item in self.errors
            if isinstance(item, dict)
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "module": self.module,
            "target": self.target,
            "target_type": self.target_type,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "sources": [source.to_dict() for source in self.sources],
            "data": self.data,
            "warnings": list(self.warnings),
            "errors": list(self.errors),
        }

    @classmethod
    def ok(
        cls,
        *,
        module: str,
        target: str,
        target_type: str,
        data: dict[str, Any] | None = None,
        sources: list[Source] | None = None,
        warnings: list[str] | None = None,
    ) -> "ModuleResult":
        return cls(
            module=module,
            target=target,
            target_type=target_type,
            status="ok",
            data=data or {},
            sources=sources or [],
            warnings=warnings or [],
        )

    @classmethod
    def partial(
        cls,
        *,
        module: str,
        target: str,
        target_type: str,
        data: dict[str, Any] | None = None,
        sources: list[Source] | None = None,
        warnings: list[str] | None = None,
        errors: list[dict[str, str]] | None = None,
    ) -> "ModuleResult":
        return cls(
            module=module,
            target=target,
            target_type=target_type,
            status="partial",
            data=data or {},
            sources=sources or [],
            warnings=warnings or [],
            errors=errors or [],
        )

    @classmethod
    def failure(
        cls,
        *,
        module: str,
        target: str,
        target_type: str,
        code: str,
        message: str,
        data: dict[str, Any] | None = None,
        sources: list[Source] | None = None,
        warnings: list[str] | None = None,
        errors: list[dict[str, str]] | None = None,
    ) -> "ModuleResult":
        return cls(
            module=module,
            target=target,
            target_type=target_type,
            status="error",
            data=data or {},
            sources=sources or [],
            warnings=warnings or [],
            errors=[{"code": code, "message": message}, *(errors or [])],
        )

    @classmethod
    def cancelled(
        cls,
        *,
        module: str,
        target: str,
        target_type: str,
        data: dict[str, Any] | None = None,
        sources: list[Source] | None = None,
        warnings: list[str] | None = None,
    ) -> "ModuleResult":
        return cls(
            module=module,
            target=target,
            target_type=target_type,
            status="cancelled",
            data=data or {},
            sources=sources or [],
            warnings=warnings or [],
        )


def apply_timing(result: ModuleResult, *, started_at: str, finished_at: str, duration_ms: int) -> ModuleResult:
    result.started_at = started_at
    result.finished_at = finished_at
    result.duration_ms = max(0, int(duration_ms))
    return result
