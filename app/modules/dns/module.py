"""Módulo DNS mediante DNS-over-HTTPS, con TTL y fuentes."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from ...core import doh
from ...core.doh import TYPE_IDS  # noqa: F401 (reexportado para pruebas)
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

RECORD_TYPES = ("A", "AAAA", "MX", "NS", "TXT", "SOA", "CNAME", "CAA")


@register_module(
    name="dns",
    label="DNS",
    description="Registros A, AAAA, MX, NS, TXT, SOA, CNAME y CAA mediante DNS-over-HTTPS.",
    target_types={"domain"},
    timeout=30,
)
def run(ctx: ModuleContext) -> ModuleResult:
    errors: list[dict] = []
    sources: list[Source] = []
    records: dict[str, list[dict]] = {}
    statuses: list[int] = []
    answered = 0
    responded = 0

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(
                doh.query,
                ctx.client,
                ctx.target.value,
                rtype,
                timeout=ctx.request_timeout(8),
                cancel=ctx.cancel,
            ): rtype
            for rtype in RECORD_TYPES
        }
        for future in as_completed(futures):
            rtype = futures[future]
            try:
                answer = future.result()
            except CancelledError:
                for pending in futures:
                    pending.cancel()
                raise

            if answer.provider:
                responded += 1
                sources.append(Source(name=answer.provider, url=answer.url or ""))
                if answer.status is not None:
                    statuses.append(int(answer.status))
            if answer.error:
                errors.append(
                    {"code": "dns_query_failed", "message": f"{answer.error} ({rtype})"}
                )
            if answer.records:
                answered += 1
                deduped: dict[str, dict] = {}
                for item in answer.records:
                    key = item["value"]
                    if key not in deduped or (
                        item["ttl"] is not None
                        and (
                            deduped[key]["ttl"] is None
                            or item["ttl"] < deduped[key]["ttl"]
                        )
                    ):
                        deduped[key] = item
                records[rtype] = list(deduped.values())

    ordered = {rtype: records[rtype] for rtype in RECORD_TYPES if rtype in records}
    addresses = [
        item["value"] for item in ordered.get("A", []) + ordered.get("AAAA", [])
    ]

    warnings: list[str] = []
    if 3 in statuses:
        warnings.append("El dominio no existe (NXDOMAIN) según el resolver.")
    if not any(ordered.values()):
        warnings.append("No se obtuvieron registros DNS para el dominio.")
    if not ordered.get("MX"):
        warnings.append("Sin MX: el dominio no parece recibir correo.")
    if not ordered.get("TXT"):
        warnings.append("Sin TXT: no se observan SPF/DKIM/DMARC a simple vista.")

    data = {
        "domain": ctx.target.value,
        "records": ordered,
        "addresses": addresses,
        "types_queried": list(RECORD_TYPES),
    }
    if responded == 0 and errors:
        return ModuleResult.failure(
            module="dns",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="dns_unavailable",
            message="Ningún proveedor DNS-over-HTTPS respondió correctamente.",
            data=data,
            sources=sources,
            warnings=warnings,
        )
    if errors:
        return ModuleResult.partial(
            module="dns",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    return ModuleResult.ok(
        module="dns",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )
