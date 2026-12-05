"""Exportador Markdown legible y completo."""

from __future__ import annotations

import json

from ..core.branding import APP_NAME, APP_VERSION
from ..core.results import utc_now_iso
from .json_exporter import filename


def _clean(value) -> str:
    return str(value or "").replace("\x00", "").strip()


def _fence(data) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    return "~~~json\n" + text.replace("~~~", "~ ~ ~") + "\n~~~"


def export_markdown(investigation: dict) -> str:
    modules = investigation.get("modules") or []
    lines = [
        f"# Informe OSINT · {_clean(investigation.get('target'))}",
        "",
        f"- **Aplicación:** {APP_NAME} {APP_VERSION}",
        f"- **Exportado:** {utc_now_iso()}",
        f"- **Objetivo:** `{_clean(investigation.get('target'))}`",
        f"- **Tipo:** {_clean(investigation.get('target_type'))}",
        f"- **Modalidad:** {_clean(investigation.get('mode'))}",
        f"- **Estado:** {_clean(investigation.get('status'))}",
        f"- **Creado:** {_clean(investigation.get('created_at'))}",
        f"- **Duración:** {investigation.get('duration_ms') or 0} ms",
    ]
    if investigation.get("error"):
        lines.append(f"- **Error:** {_clean(investigation['error'])}")
    lines.append("")

    lines.extend(
        [
            "## Resumen de módulos",
            "",
            "| Módulo | Estado | Duración | Fuentes | Errores |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for module in modules:
        lines.append(
            "| {module} | {status} | {duration} ms | {sources} | {errors} |".format(
                module=_clean(module.get("module")),
                status=_clean(module.get("status")),
                duration=module.get("duration_ms") or 0,
                sources=len(module.get("sources") or []),
                errors=len(module.get("errors") or []),
            )
        )
    lines.append("")

    graph = investigation.get("graph") or {}
    timeline = investigation.get("timeline") or {}
    report = investigation.get("report") or {}
    if graph or timeline or report:
        lines.extend(["## Inteligencia correlacionada", ""])
        summary = report.get("summary") or {}
        lines.append(
            f"- **Entidades:** {summary.get('graph_nodes', 0)} · "
            f"**Relaciones:** {summary.get('graph_edges', 0)} · "
            f"**Correlaciones:** {summary.get('correlations', 0)} · "
            f"**Eventos:** {summary.get('timeline_events', 0)}"
        )
        lines.append("")
        correlations = graph.get("correlations") or []
        if correlations:
            lines.extend(["### Correlaciones", "", "| Tipo | Entidad | Módulos |", "|---|---|---|"])
            for item in correlations[:30]:
                lines.append(
                    "| {kind} | `{value}` | {modules} |".format(
                        kind=_clean(item.get("kind")),
                        value=_clean(item.get("value")),
                        modules=_clean(", ".join(str(x) for x in (item.get("modules") or []))),
                    )
                )
            lines.append("")
        entities = report.get("entities") or []
        if entities:
            lines.extend(["### Entidades", "", "| Tipo | Valor | Módulos |", "|---|---|---|"])
            for item in entities[:40]:
                lines.append(
                    "| {type} | `{value}` | {modules} |".format(
                        type=_clean(item.get("type")),
                        value=_clean(item.get("value")),
                        modules=_clean(", ".join(str(x) for x in (item.get("modules") or []))),
                    )
                )
            lines.append("")
        events = timeline.get("events") or []
        if events:
            lines.extend(["### Timeline", "", "| Hora | Tipo | Evento | Módulo |", "|---|---|---|---|"])
            for event in events[:50]:
                lines.append(
                    "| {at} | {kind} | {title} | {module} |".format(
                        at=_clean(str(event.get("at") or "")[:19]),
                        kind=_clean(event.get("kind")),
                        title=_clean(event.get("title")),
                        module=_clean(event.get("module")),
                    )
                )
            lines.append("")

    for module in modules:
        lines.extend(
            [
                f"## {_clean(module.get('module'))}",
                "",
                f"- **Estado:** {_clean(module.get('status'))}",
                f"- **Inicio:** {_clean(module.get('started_at'))}",
                f"- **Fin:** {_clean(module.get('finished_at'))}",
                f"- **Duración:** {module.get('duration_ms') or 0} ms",
                "",
            ]
        )
        sources = module.get("sources") or []
        if sources:
            lines.append("**Fuentes**")
            lines.append("")
            for source in sources:
                url = source.get("url") or ""
                label = source.get("name") or "fuente"
                lines.append(f"- {label}" + (f": <{url}>" if url else ""))
            lines.append("")
        warnings = module.get("warnings") or []
        if warnings:
            lines.append("**Advertencias**")
            lines.append("")
            lines.extend(f"- {_clean(item)}" for item in warnings)
            lines.append("")
        errors = module.get("errors") or []
        if errors:
            lines.append("**Errores**")
            lines.append("")
            for error in errors:
                lines.append(
                    f"- `{_clean(error.get('code'))}`: {_clean(error.get('message'))}"
                )
            lines.append("")
        lines.append("**Datos**")
        lines.append("")
        lines.append(_fence(module.get("data") or {}))
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "Generado por una herramienta OSINT local. Los datos provienen de fuentes "
            "públicas y deben verificarse antes de usarse.",
            "",
        ]
    )
    return "\n".join(lines)


def markdown_filename(investigation: dict) -> str:
    return filename(investigation, "md")
