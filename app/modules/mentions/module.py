"""Web & Social Mentions: búsquedas por red y APIs públicas sin login."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

from ...core.errors import CancelledError
from ...core.mentions import (
    build_queries,
    clean_alias,
    dedupe_results,
    parse_github_profile,
    parse_github_users,
    parse_gitlab_users,
    parse_hackernews,
    parse_mastodon,
    parse_stackexchange,
    platform_links,
    summarize,
)
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

GITHUB_API = "https://api.github.com"
GITLAB_API = "https://gitlab.com/api/v4/users"
HN_API = "https://hn.algolia.com/api/v1/search"
STACK_API = "https://api.stackexchange.com/2.3/search/advanced"
MASTODON_API = "https://mastodon.social/api/v2/search"


def _github_headers(ctx: ModuleContext) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Docket-OSINT",
    }
    token = ctx.settings.github_token if ctx.settings else ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _json(ctx: ModuleContext, url: str, headers: dict[str, str] | None = None):
    ctx.check_cancelled()
    return ctx.client.get_json(
        url,
        headers=headers,
        timeout=ctx.request_timeout(12),
        cancel=ctx.cancel,
    )


def _github(ctx: ModuleContext, alias: str, *, allow_partial: bool = False) -> tuple[list[dict], dict | None]:
    allow_partial = allow_partial or ctx.target.type.value == "text" or " " in alias
    search_url = f"{GITHUB_API}/search/users?q={quote(alias)}&per_page=20"
    headers = _github_headers(ctx)
    try:
        payload, response = _json(ctx, search_url, headers)
        if response.status == 200:
            return parse_github_users(payload, alias, allow_partial=allow_partial), None
        if response.status not in (401, 403, 429, 500, 502, 503, 504):
            return [], {
                "source": "GitHub",
                "message": f"GitHub devolvió HTTP {response.status}.",
            }
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        failure = f"GitHub: {exc}"
    else:
        failure = "GitHub: búsqueda limitada."

    # La búsqueda tiene un límite propio; el perfil exacto usa el límite general.
    if allow_partial:
        return [], None
    exact_url = f"{GITHUB_API}/users/{quote(alias)}"
    try:
        payload, response = _json(ctx, exact_url, headers)
        if response.status == 200:
            return parse_github_profile(payload, alias), None
        if response.status == 404:
            return [], None
        return [], {"source": "GitHub", "message": f"GitHub devolvió HTTP {response.status}."}
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return [], {"source": "GitHub", "message": f"{failure} {exc}"[:400]}


def _gitlab(ctx: ModuleContext, alias: str) -> tuple[list[dict], dict | None]:
    url = f"{GITLAB_API}?username={quote(alias)}"
    try:
        payload, response = _json(ctx, url, {"User-Agent": "Docket-OSINT"})
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return [], {"source": "GitLab", "message": f"No se pudo consultar: {exc}"[:400]}
    if response.status != 200:
        return [], {"source": "GitLab", "message": f"GitLab devolvió HTTP {response.status}."}
    return parse_gitlab_users(payload, alias), None


def _hackernews(ctx: ModuleContext, alias: str) -> tuple[list[dict], dict | None]:
    url = f"{HN_API}?query={quote(alias)}&hitsPerPage=20"
    try:
        payload, response = _json(ctx, url, {"User-Agent": "Docket-OSINT"})
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return [], {"source": "Hacker News", "message": f"No se pudo consultar: {exc}"[:400]}
    if response.status != 200:
        return [], {"source": "Hacker News", "message": f"Hacker News devolvió HTTP {response.status}."}
    return parse_hackernews(payload, alias), None


def _stackexchange(ctx: ModuleContext, alias: str) -> tuple[list[dict], dict | None]:
    url = (
        f"{STACK_API}?order=desc&sort=relevance&q={quote(alias)}"
        "&site=stackoverflow&pagesize=20&filter=withbody"
    )
    try:
        payload, response = _json(ctx, url, {"User-Agent": "Docket-OSINT"})
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return [], {"source": "Stack Overflow", "message": f"No se pudo consultar: {exc}"[:400]}
    if response.status != 200:
        return [], {
            "source": "Stack Overflow",
            "message": f"Stack Exchange devolvió HTTP {response.status}.",
        }
    return parse_stackexchange(payload, alias), None


def _mastodon(ctx: ModuleContext, alias: str) -> tuple[list[dict], dict | None]:
    url = f"{MASTODON_API}?q={quote(alias)}&type=statuses&limit=20"
    try:
        payload, response = _json(ctx, url, {"User-Agent": "Docket-OSINT"})
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        return [], {"source": "Mastodon", "message": f"No se pudo consultar: {exc}"[:400]}
    if response.status != 200:
        return [], {"source": "Mastodon", "message": f"Mastodon devolvió HTTP {response.status}."}
    return parse_mastodon(payload, alias), None


SOURCES: tuple[tuple[str, str, Callable], ...] = (
    ("GitHub", GITHUB_API, _github),
    ("GitLab", GITLAB_API, _gitlab),
    ("Hacker News", HN_API, _hackernews),
    ("Stack Overflow", STACK_API, _stackexchange),
    ("Mastodon", MASTODON_API, _mastodon),
)


@register_module(
    name="mentions",
    label="Menciones web y redes",
    description=(
        "Menciones y perfiles públicos en LinkedIn, X, Instagram, Facebook, "
        "TikTok, Reddit, GitHub, foros y web, más búsquedas asistidas."
    ),
    target_types={"username", "text"},
    timeout=55,
)
def run(ctx: ModuleContext) -> ModuleResult:
    alias = clean_alias(ctx.target.value)
    if len(alias) > 120 or len(alias.split()) > 12:
        return ModuleResult.failure(
            module="mentions",
            target=alias,
            target_type=ctx.target.type.value,
            code="invalid_target",
            message="Para menciones usá un alias o un nombre de hasta 120 caracteres.",
        )
    named = ctx.target.type.value == "text" or " " in alias
    if not alias:
        return ModuleResult.failure(
            module="mentions",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="invalid_target",
            message="El alias está vacío.",
        )

    results: list[dict] = []
    source_errors: list[dict] = []
    checked: list[dict] = []
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        futures = {
            pool.submit(func, ctx, alias): (name, url)
            for name, url, func in SOURCES
        }
        for future in as_completed(futures):
            name, url = futures[future]
            try:
                items, error = future.result()
            except CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                items, error = [], {
                    "source": name,
                    "message": f"Error inesperado: {exc}"[:400],
                }
            results.extend(items)
            checked.append(
                {
                    "name": name,
                    "url": url,
                    "state": "error" if error else "ok",
                    "results": len(items),
                }
            )
            if error:
                source_errors.append(error)

    results = dedupe_results(results)
    counts = summarize(results)
    source_order = {name: index for index, (name, _url, _func) in enumerate(SOURCES)}
    checked.sort(key=lambda item: source_order.get(str(item.get("name")), len(source_order)))
    source_errors.sort(key=lambda item: source_order.get(str(item.get("source")), len(source_order)))
    warnings = [
        "LinkedIn, X, Instagram, Facebook y TikTok suelen bloquear búsquedas sin login; "
        "por eso se ofrecen enlaces directos y búsquedas asistidas.",
        "Una mención pública no confirma que la cuenta pertenezca a la misma persona. "
        "Verificá el contexto antes de usarla.",
        "No se accede a contenido privado, chats ni muros de login.",
    ]
    if not results:
        warnings.append(
            "No hubo coincidencias directas en las APIs públicas. "
            "Probá las búsquedas por red de la tabla."
        )
    if source_errors:
        warnings.append(
            "Algunas fuentes automáticas no respondieron; los enlaces manuales siguen disponibles."
        )

    data = {
        "query": alias,
        "counts": counts,
        "checked_sources": checked,
        "source_errors": source_errors,
        "results": results,
        "platforms": platform_links(alias, named=named),
        "queries": build_queries(alias),
    }
    sources = [
        Source(name=name, url=url)
        for name, url, _ in SOURCES
        if not any(error.get("source") == name for error in source_errors)
    ]
    if source_errors:
        return ModuleResult.partial(
            module="mentions",
            target=alias,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=[
                {"code": "partial_source", "message": error["message"]}
                for error in source_errors
            ],
        )
    return ModuleResult.ok(
        module="mentions",
        target=alias,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )
