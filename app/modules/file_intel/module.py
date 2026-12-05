"""File Intelligence: hashes, metadata, strings, documentos y binarios."""

from __future__ import annotations

from ...core.files import analyze_file
from ...core.paths import remove_uploaded_file
from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module


@register_module(
    name="file_intel",
    label="File Intelligence",
    description=(
        "Analiza un archivo local: hashes, entropía, strings, EXIF, PDF, "
        "Office/ZIP y cabeceras PE. No ejecuta el archivo."
    ),
    target_types={"file"},
    timeout=30,
)
def run(ctx: ModuleContext) -> ModuleResult:
    try:
        data = analyze_file(ctx.target.value)
    except OSError as exc:
        if ctx.settings:
            remove_uploaded_file(ctx.settings.data_dir, ctx.target.value)
        return ModuleResult.failure(
            module="file_intel",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="file_read_error",
            message=f"No se pudo leer el archivo: {exc}",
        )
    except Exception as exc:  # noqa: BLE001 - archivo corrupto
        if ctx.settings:
            remove_uploaded_file(ctx.settings.data_dir, ctx.target.value)
        return ModuleResult.failure(
            module="file_intel",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="file_analysis_error",
            message=str(exc),
        )
    if ctx.settings:
        remove_uploaded_file(ctx.settings.data_dir, ctx.target.value)
    warnings = [
        "El archivo se analizó localmente y no se ejecutó.",
        "La copia temporal de una carga se elimina después del análisis; "
        "el archivo original del usuario no se modifica.",
        "La entropía alta sugiere cifrado o packing, no malware por sí sola.",
    ]
    return ModuleResult.ok(
        module="file_intel",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        warnings=warnings,
    )
