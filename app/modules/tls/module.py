"""Módulo de análisis TLS."""

from __future__ import annotations

from ...core.errors import CancelledError, SecurityError, UpstreamError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from ...security.tlsprobe import host_from_target, probe


@register_module(
    name="tls",
    label="Certificado TLS",
    description="Emisor, sujeto, validez, SAN, cifrado, versión y fingerprint SHA-256.",
    target_types={"domain", "url"},
    timeout=30,
    options=("port",),
)
def run(ctx: ModuleContext) -> ModuleResult:
    host = host_from_target(ctx.target.value)
    try:
        port = int(ctx.options.get("port") or 443)
    except (TypeError, ValueError):
        return ModuleResult.failure(
            module="tls",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="invalid_port",
            message="El puerto debe ser un número.",
        )
    if not 1 <= port <= 65535:
        return ModuleResult.failure(
            module="tls",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="invalid_port",
            message="El puerto debe estar entre 1 y 65535.",
        )

    try:
        data = probe(host, port, timeout=ctx.request_timeout(12))
    except CancelledError:
        raise
    except SecurityError as exc:
        return ModuleResult.failure(
            module="tls",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="blocked_target",
            message=str(exc),
        )
    except UpstreamError as exc:
        return ModuleResult.failure(
            module="tls",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="tls_error",
            message=str(exc),
        )

    return ModuleResult.ok(
        module="tls",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        sources=[Source(name="TLS", url=f"https://{host}:{port}/")],
        warnings=data.get("warnings", []),
    )
