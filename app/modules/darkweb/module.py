"""Dark Web: módulo visible como referencia, pero no utilizable.

No usa Tor, no consulta índices .onion y no realiza peticiones de red. Se
mantiene en el registro únicamente para que la interfaz muestre su estado real:
no disponible.
"""

from __future__ import annotations

from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module

UNAVAILABLE_REASON = (
    "Dark Web Search no es utilizable en esta versión. No usa Tor ni consulta "
    "índices .onion."
)


@register_module(
    name="darkweb",
    label="Dark Web Search",
    description=(
        "Módulo visible sólo como referencia. No es utilizable: no usa Tor, "
        "no consulta índices .onion y no realiza peticiones de red."
    ),
    target_types={"text"},
    timeout=1,
    available=False,
    unavailable_reason=UNAVAILABLE_REASON,
)
def run(ctx: ModuleContext) -> ModuleResult:
    return ModuleResult.failure(
        module="darkweb",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        code="module_unavailable",
        message=UNAVAILABLE_REASON,
    )
