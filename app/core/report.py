"""Resumen ejecutivo y reporte estructurado de una investigación."""

from __future__ import annotations

from typing import Any

from .results import utc_now_iso


def _count_by(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in items:
        value = str(item.get(key) or "")
        if value:
            result[value] = result.get(value, 0) + 1
    return result


def build_report(
    investigation: dict[str, Any],
    graph: dict[str, Any] | None = None,
    timeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Genera un reporte estable, sin llamadas externas, para UI/exportadores."""
    if not isinstance(investigation, dict):
        return {"generated_at": utc_now_iso(), "summary": {}, "entities": [], "modules": []}

    modules = [item for item in (investigation.get("modules") or []) if isinstance(item, dict)]
    statuses = _count_by(modules, "status")
    sources: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    errors: list[dict[str, Any]] = []
    for module in modules:
        warnings.extend(str(item) for item in (module.get("warnings") or []))
        errors.extend(item for item in (module.get("errors") or []) if isinstance(item, dict))
        for source in module.get("sources") or []:
            if not isinstance(source, dict):
                continue
            key = str(source.get("url") or source.get("name") or "")
            if key:
                sources[key] = source

    nodes = list((graph or {}).get("nodes") or [])
    entities = [
        {
            "type": node.get("type"),
            "value": node.get("value"),
            "modules": node.get("modules") or [],
            "count": node.get("count") or 0,
        }
        for node in nodes
        if node.get("type") not in {"source"}
    ]
    entities.sort(key=lambda item: (-len(item["modules"]), -int(item["count"] or 0), str(item["value"])))
    timeline_events = list((timeline or {}).get("events") or [])
    summary = {
        "target": investigation.get("target"),
        "target_type": investigation.get("target_type"),
        "status": investigation.get("status"),
        "mode": investigation.get("mode"),
        "duration_ms": investigation.get("duration_ms"),
        "modules": len(modules),
        "module_statuses": statuses,
        "sources": len(sources),
        "warnings": len(warnings),
        "errors": len(errors),
        "graph_nodes": len(nodes),
        "graph_edges": len((graph or {}).get("edges") or []),
        "correlations": len((graph or {}).get("correlations") or []),
        "timeline_events": len(timeline_events),
    }
    return {
        "generated_at": utc_now_iso(),
        "summary": summary,
        "entities": entities[:100],
        "correlations": list((graph or {}).get("correlations") or [])[:40],
        "modules": [
            {
                "module": item.get("module"),
                "status": item.get("status"),
                "duration_ms": item.get("duration_ms"),
                "sources": len(item.get("sources") or []),
                "warnings": len(item.get("warnings") or []),
                "errors": len(item.get("errors") or []),
            }
            for item in modules
        ],
        "sources": list(sources.values())[:100],
        "warnings": warnings[:50],
        "errors": errors[:50],
    }
