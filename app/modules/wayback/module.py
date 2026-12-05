"""Historial de capturas en Internet Archive."""

from __future__ import annotations

import urllib.parse

from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module


def _date(timestamp: str) -> str:
    if len(timestamp) >= 14:
        return (
            f"{timestamp[0:4]}-{timestamp[4:6]}-{timestamp[6:8]} "
            f"{timestamp[8:10]}:{timestamp[10:12]}:{timestamp[12:14]}"
        )
    return timestamp


def _cdx(ctx: ModuleContext, target: str, timeout: float, limit: str = "1000"):
    params = {
        "url": target,
        "output": "json",
        "fl": "timestamp,original,statuscode,mimetype",
        "limit": limit,
    }
    if limit == "1000":
        params["collapse"] = "timestamp:6"
    url = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(params)
    try:
        rows, response = ctx.client.get_json(
            url,
            timeout=ctx.request_timeout(timeout),
            cancel=ctx.cancel,
            retries=0,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return None, url, str(exc)
    if response.status != 200:
        return None, url, f"HTTP {response.status}"
    if not isinstance(rows, list):
        return None, url, "respuesta inesperada"
    return rows, url, None


def _snapshots(rows: list) -> list[dict]:
    data_rows = rows[1:] if rows and rows[0] and rows[0][0] == "timestamp" else rows
    result = []
    for row in data_rows or []:
        if not isinstance(row, list) or len(row) < 3:
            continue
        timestamp, original, status = row[0], row[1], row[2]
        if not str(timestamp).isdigit():
            continue
        result.append(
            {
                "timestamp": timestamp,
                "date": _date(timestamp),
                "url": original,
                "status": status,
                "mime": row[3] if len(row) > 3 else "",
                "snapshot": f"https://web.archive.org/web/{timestamp}/{original}",
            }
        )
    return result


@register_module(
    name="wayback",
    label="Wayback Machine",
    description="Primera/última captura, cantidad y enlaces al historial de Internet Archive.",
    target_types={"domain", "url"},
    timeout=90,
)
def run(ctx: ModuleContext) -> ModuleResult:
    if ctx.target.type.value == "url":
        target = ctx.target.value
        probe = target
    else:
        target = ctx.target.value
        probe = f"https://{ctx.target.value}/"

    closest = None
    availability_error = ""
    try:
        availability, response = ctx.client.get_json(
            "https://archive.org/wayback/available?"
            + urllib.parse.urlencode({"url": probe}),
            timeout=ctx.request_timeout(12),
            cancel=ctx.cancel,
            retries=0,
        )
        if response.status == 200 and isinstance(availability, dict):
            closest = availability.get("archived_snapshots", {}).get("closest")
        else:
            availability_error = f"HTTP {response.status}"
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        availability_error = str(exc)

    rows, cdx_url, cdx_error = _cdx(ctx, target, 35)
    fallback_used = False
    if not rows or len(rows) <= 1:
        first, first_url, first_error = _cdx(ctx, target, 12, "20")
        last, last_url, last_error = _cdx(ctx, target, 12, "-20")
        if first or last:
            rows = (first or []) + (last or [])
            cdx_url = first_url or last_url or cdx_url
            fallback_used = True
            cdx_error = None
        else:
            cdx_error = cdx_error or first_error or last_error

    snapshots = _snapshots(rows or [])
    # Deduplicar por timestamp+URL y ordenar.
    unique = {}
    for item in snapshots:
        unique[(item["timestamp"], item["url"])] = item
    snapshots = sorted(unique.values(), key=lambda item: item["timestamp"])

    if not snapshots and not closest:
        return ModuleResult.failure(
            module="wayback",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="wayback_unavailable",
            message=f"No se pudo obtener el historial: {cdx_error or 'sin capturas'}",
        )
    if not snapshots and closest:
        return ModuleResult.partial(
            module="wayback",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data={"target": probe, "closest": closest, "total": 0, "snapshots": []},
            sources=[Source(name="Wayback availability", url=probe)],
            warnings=[f"CDX no respondió: {cdx_error or 'sin datos'}."],
            errors=[{"code": "cdx_unavailable", "message": cdx_error or "sin datos"}],
        )

    first = snapshots[0]
    last = snapshots[-1]
    recent = list(reversed(snapshots[-20:]))
    warnings = []
    if not snapshots:
        warnings.append("No hay capturas para este objetivo.")
    if fallback_used:
        warnings.append("Se usó una consulta CDX alternativa; el total puede ser parcial.")
    if len(snapshots) >= 1000:
        warnings.append("Se alcanzó el límite de 1000 filas; puede haber más capturas.")
    if availability_error:
        warnings.append(f"API de disponibilidad: {availability_error}")

    return ModuleResult.ok(
        module="wayback",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={
            "target": probe,
            "closest": closest,
            "total": len(snapshots),
            "first": first,
            "last": last,
            "snapshots": recent,
        },
        sources=[
            Source(name="Wayback availability", url="https://archive.org/wayback/available"),
            Source(name="Wayback CDX", url=cdx_url),
        ],
        warnings=warnings,
    )
