"""Errores de la aplicación con representación pública segura."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Error base. Nunca incluye trazas ni secretos en su forma pública."""

    code = "app_error"
    http_status = 500

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = str(message)
        self.details = details or {}

    def to_public(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.details:
            payload["details"] = self.details
        return payload

    def __str__(self) -> str:
        return self.message


class ConfigError(AppError):
    code = "configuration_error"


class ValidationError(AppError):
    code = "validation_error"
    http_status = 400


class SecurityError(AppError):
    code = "blocked_request"
    http_status = 400


class UpstreamError(AppError):
    code = "upstream_error"
    http_status = 502


class RateLimitedError(UpstreamError):
    code = "rate_limited"
    http_status = 429


class PayloadTooLarge(AppError):
    code = "payload_too_large"
    http_status = 413


class ModuleTimeoutError(AppError):
    code = "module_timeout"
    http_status = 504


class CancelledError(AppError):
    code = "cancelled"
    http_status = 499


class ModuleError(AppError):
    code = "module_error"
    http_status = 500
