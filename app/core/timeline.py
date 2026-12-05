"""Timeline de una investigación a partir de resultados y correlaciones."""

from __future__ import annotations

from typing import Any

from .results import utc_now_iso


def _event(
    at: str,
    kind: str,
    title: str,
    *,
    detail: str = "",
    module: str = "",
    status: str = "",
    duration_ms: int | None = None,
    related: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "at": at or "",
        "kind": kind,
        "title": title,
        "detail": detail,
        "module": module,
        "status": status,
        "duration_ms": duration_ms,
        "related": related or [],
    }


def build_timeline(investigation: dict[str, Any], graph: dict[str, Any] | None = None) -> dict[str, Any]:
    """Devuelve eventos cronológicos y un resumen de la investigación."""
    if not isinstance(investigation, dict):
        return {"events": [], "count": 0, "started_at": "", "finished_at": ""}

    events: list[dict[str, Any]] = []
    target = str(investigation.get("target") or "")
    events.append(
        _event(
            str(investigation.get("created_at") or ""),
            "investigation",
            "Investigación creada",
            detail=target,
            status=str(investigation.get("status") or ""),
        )
    )
    if investigation.get("started_at"):
        events.append(
            _event(
                str(investigation.get("started_at")),
                "investigation",
                "Investigación iniciada",
                detail=f"{investigation.get('mode', '')} · {target}",
                status="running",
            )
        )

    modules = [item for item in (investigation.get("modules") or []) if isinstance(item, dict)]
    for module in modules:
        name = str(module.get("module") or "module")
        started = str(module.get("started_at") or "")
        finished = str(module.get("finished_at") or "")
        status = str(module.get("status") or "")
        duration = module.get("duration_ms")
        if started:
            events.append(
                _event(
                    started,
                    "module",
                    f"Módulo {name} iniciado",
                    module=name,
                    status="running",
                )
            )
        if finished:
            warnings = module.get("warnings") or []
            errors = module.get("errors") or []
            detail = ""
            if errors:
                detail = "; ".join(str(item.get("message") or "") for item in errors if isinstance(item, dict))
            elif warnings:
                detail = "; ".join(str(item) for item in warnings)
            events.append(
                _event(
                    finished,
                    "module",
                    f"Módulo {name} finalizado",
                    detail=detail,
                    module=name,
                    status=status,
                    duration_ms=int(duration) if isinstance(duration, (int, float)) else None,
                )
            )

    if graph:
        for correlation in (graph.get("correlations") or [])[:40]:
            at = str(investigation.get("finished_at") or investigation.get("started_at") or "")
            kind = str(correlation.get("kind") or "correlation")
            value = str(correlation.get("value") or "")
            related = [str(item) for item in (correlation.get("related") or [])]
            events.append(
                _event(
                    at,
                    "correlation",
                    "Correlación detectada",
                    detail=f"{kind}: {value}",
                    module=", ".join(str(item) for item in (correlation.get("modules") or [])),
                    related=related,
                )
            )

    if investigation.get("finished_at"):
        events.append(
            _event(
                str(investigation.get("finished_at")),
                "investigation",
                "Investigación finalizada",
                status=str(investigation.get("status") or ""),
                duration_ms=int(investigation.get("duration_ms") or 0),
                detail=str(investigation.get("error") or ""),
            )
        )

    events.sort(key=lambda item: (str(item.get("at") or ""), str(item.get("kind") or ""), str(item.get("title") or "")))
    return {
        "events": events,
        "count": len(events),
        "started_at": str(investigation.get("started_at") or ""),
        "finished_at": str(investigation.get("finished_at") or ""),
        "generated_at": utc_now_iso(),
    }
