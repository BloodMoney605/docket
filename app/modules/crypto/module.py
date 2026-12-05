"""Crypto local: validación de direcciones Bitcoin/Ethereum sin blockchain."""

from __future__ import annotations

from ...core.crypto import analyze_crypto
from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module


@register_module(
    name="crypto",
    label="Crypto Intelligence",
    description=(
        "Valida direcciones Bitcoin Base58Check/Bech32 y Ethereum. "
        "No consulta blockchain, balances ni sanciones."
    ),
    target_types={"crypto"},
    timeout=10,
    unstable=True,
)
def run(ctx: ModuleContext) -> ModuleResult:
    data = analyze_crypto(ctx.target.value)
    warnings = [
        "Módulo inestable: la validación puede cambiar entre versiones.",
        "Validación local de formato/checksum; no prueba titularidad.",
        "No consulta balances, transacciones ni listas de sanciones.",
    ]
    if data.get("error"):
        data["warnings"] = warnings
        return ModuleResult.ok(
            module="crypto",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data=data,
            warnings=warnings,
        )
    return ModuleResult.ok(
        module="crypto",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        warnings=warnings,
    )
