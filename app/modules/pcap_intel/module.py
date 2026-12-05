"""PCAP Intelligence: resumen local de tráfico, DNS, HTTP y TLS SNI."""

from __future__ import annotations

from ...core.paths import remove_uploaded_file
from ...core.pcap import analyze_pcap
from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module


@register_module(
    name="pcap_intel",
    label="PCAP Intelligence",
    description=(
        "Analiza un PCAP clásico local: paquetes, protocolos, talkers, DNS, "
        "HTTP, TLS SNI y eventos. No reensambla contenido ni ejecuta tráfico."
    ),
    target_types={"pcap"},
    timeout=60,
)
def run(ctx: ModuleContext) -> ModuleResult:
    try:
        data = analyze_pcap(ctx.target.value)
    except (OSError, ValueError) as exc:
        if ctx.settings:
            remove_uploaded_file(ctx.settings.data_dir, ctx.target.value)
        return ModuleResult.failure(
            module="pcap_intel",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="pcap_error",
            message=str(exc),
        )
    if ctx.settings:
        remove_uploaded_file(ctx.settings.data_dir, ctx.target.value)
    warnings = [
        "Solo se soporta PCAP clásico; PCAPng debe convertirse.",
        "La copia temporal de una carga se elimina después del análisis.",
        "El parser es acotado y no reconstruye flujos completos.",
    ]
    return ModuleResult.ok(
        module="pcap_intel",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        warnings=warnings,
    )
