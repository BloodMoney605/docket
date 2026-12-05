"""Menciones públicas en redes sociales y web.

Este módulo no scrapea buscadores ni evade muros de login. Genera búsquedas
asistidas por red y normaliza únicamente respuestas JSON de APIs públicas.
Cada resultado conserva la consulta y la fuente para que el analista pueda
verificarlo.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from urllib.parse import quote, quote_plus

MAX_RESULTS = 80
MAX_SNIPPET = 420

ENGINES = {
    "google": ("Google", "https://www.google.com/search?q={q}"),
    "bing": ("Bing", "https://www.bing.com/search?q={q}"),
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q={q}"),
    "qwant": ("Qwant", "https://www.qwant.com/?q={q}"),
}

PLATFORMS = (
    {
        "id": "linkedin",
        "name": "LinkedIn",
        "category": "Profesional",
        "domain": "linkedin.com",
        "profile": "https://www.linkedin.com/in/{u}/",
        "search": "https://www.linkedin.com/search/results/content/?keywords={q}",
        "note": "LinkedIn suele pedir login y bloquea búsquedas automáticas; usá el enlace.",
    },
    {
        "id": "x",
        "name": "X / Twitter",
        "category": "Social",
        "domain": "x.com",
        "profile": "https://x.com/{u}",
        "search": "https://x.com/search?q={q}&src=typed_query&f=live",
        "note": "La búsqueda de X requiere sesión; el enlace abre la búsqueda en vivo.",
    },
    {
        "id": "instagram",
        "name": "Instagram",
        "category": "Social",
        "domain": "instagram.com",
        "profile": "https://www.instagram.com/{u}/",
        "search": "https://www.instagram.com/explore/search/keyword/?q={q}",
        "note": "Instagram limita la búsqueda sin login.",
    },
    {
        "id": "facebook",
        "name": "Facebook",
        "category": "Social",
        "domain": "facebook.com",
        "profile": "https://www.facebook.com/{u}",
        "search": "https://www.facebook.com/search/top?q={q}",
        "note": "Facebook limita la búsqueda sin login.",
    },
    {
        "id": "tiktok",
        "name": "TikTok",
        "category": "Video",
        "domain": "tiktok.com",
        "profile": "https://www.tiktok.com/@{u}",
        "search": "https://www.tiktok.com/search?q={q}",
        "note": "TikTok puede mostrar un muro de login.",
    },
    {
        "id": "reddit",
        "name": "Reddit",
        "category": "Foros",
        "domain": "reddit.com",
        "profile": "https://www.reddit.com/user/{u}/",
        "search": "https://www.reddit.com/search/?q={q}",
        "note": "Reddit puede bloquear la API anónima; el enlace usa la interfaz web.",
    },
    {
        "id": "github",
        "name": "GitHub",
        "category": "Código",
        "domain": "github.com",
        "profile": "https://github.com/{u}",
        "search": "https://github.com/search?q={q}&type=users",
        "note": "La API pública de GitHub se consulta en vivo.",
    },
    {
        "id": "gitlab",
        "name": "GitLab",
        "category": "Código",
        "domain": "gitlab.com",
        "profile": "https://gitlab.com/{u}",
        "search": "https://gitlab.com/search?search={q}",
        "note": "La API pública de GitLab se consulta en vivo.",
    },
    {
        "id": "mastodon",
        "name": "Mastodon",
        "category": "Social federado",
        "domain": "mastodon.social",
        "profile": "https://mastodon.social/@{u}",
        "search": "https://mastodon.social/search?q={q}",
        "note": "Solo se consulta mastodon.social; el alias puede existir en otra instancia.",
    },
    {
        "id": "hackernews",
        "name": "Hacker News",
        "category": "Foros",
        "domain": "news.ycombinator.com",
        "profile": "https://news.ycombinator.com/user?id={u}",
        "search": "https://hn.algolia.com/?q={q}",
        "note": "La API pública de Algolia se consulta en vivo.",
    },
    {
        "id": "stackoverflow",
        "name": "Stack Overflow",
        "category": "Foros técnicos",
        "domain": "stackoverflow.com",
        "search": "https://stackoverflow.com/search?q={q}",
        "note": "La API pública de Stack Exchange se consulta en vivo.",
    },
    {
        "id": "telegram",
        "name": "Telegram",
        "category": "Mensajería",
        "domain": "t.me",
        "profile": "https://t.me/{u}",
        "search": "https://t.me/s/{u}",
        "note": "Solo canales públicos; no se accede a chats privados.",
    },
    {
        "id": "youtube",
        "name": "YouTube",
        "category": "Video",
        "domain": "youtube.com",
        "profile": "https://www.youtube.com/@{u}",
        "search": "https://www.youtube.com/results?search_query={q}",
        "note": "YouTube puede mostrar resultados personalizados o un muro de login.",
    },
    {
        "id": "threads",
        "name": "Threads",
        "category": "Social",
        "domain": "threads.net",
        "profile": "https://www.threads.net/@{u}",
        "note": "Threads limita la búsqueda sin login.",
    },
    {
        "id": "bluesky",
        "name": "Bluesky",
        "category": "Social",
        "domain": "bsky.app",
        "profile": "https://bsky.app/profile/{u}",
        "search": "https://bsky.app/search?q={q}",
        "note": "La búsqueda pública de Bluesky puede variar por sesión.",
    },
    {
        "id": "pinterest",
        "name": "Pinterest",
        "category": "Social",
        "domain": "pinterest.com",
        "profile": "https://www.pinterest.com/{u}/",
        "search": "https://www.pinterest.com/search/pins/?q={q}",
        "note": "Pinterest puede limitar la búsqueda sin login.",
    },
)

TAG_RE = re.compile(r"<[^>]+>")


def clean_alias(value: str) -> str:
    """Normaliza un alias sin alterar mayúsculas ni separadores."""
    alias = str(value or "").strip().lstrip("@")
    return re.sub(r"\s+", " ", alias).strip()


def _quote_path(alias: str) -> str:
    return quote(alias, safe="")


def _quote_query(value: str) -> str:
    return quote_plus(value, safe="")


def _site_query(domain: str, alias: str) -> str:
    return f'site:{domain} "{alias}"'


def _engine_links(query: str) -> dict[str, str]:
    encoded = _quote_query(query)
    return {key: template.format(q=encoded) for key, (_, template) in ENGINES.items()}


def _format_template(template: str, alias: str) -> str:
    return (
        template.replace("{u}", _quote_path(alias))
        .replace("{q}", _quote_query(alias))
    )


def platform_links(alias: str, *, named: bool = False) -> list[dict[str, str]]:
    """Devuelve una entrada por red con perfil, búsqueda y búsqueda por sitio."""
    alias = clean_alias(alias)
    rows: list[dict[str, str]] = []
    for platform in PLATFORMS:
        profile = platform.get("profile", "")
        search = platform.get("search", "")
        domain = platform.get("domain", "")
        rows.append(
            {
                "id": platform["id"],
                "name": platform["name"],
                "category": platform["category"],
                "profile_url": ""
                if named
                else (_format_template(profile, alias) if profile else ""),
                "search_url": _format_template(search, alias) if search else "",
                "site_search_url": "https://www.google.com/search?q="
                + _quote_query(_site_query(domain, alias))
                if domain
                else "",
                "note": platform.get("note", ""),
            }
        )
    return rows


def build_queries(alias: str) -> list[dict]:
    """Consultas listas para abrir en Google, Bing, DuckDuckGo y Qwant."""
    alias = clean_alias(alias)
    quoted = f'"{alias}"'
    templates = [
        ("Búsqueda exacta", quoted),
        ("LinkedIn · perfiles y contenido", f"site:linkedin.com {quoted}"),
        ("X / Twitter", f"site:x.com {quoted}"),
        (
            "Instagram y Facebook",
            f"({quoted} site:instagram.com OR {quoted} site:facebook.com)",
        ),
        (
            "TikTok y YouTube",
            f"({quoted} site:tiktok.com OR {quoted} site:youtube.com)",
        ),
        (
            "Reddit y foros",
            f"({quoted} site:reddit.com OR {quoted} site:stackoverflow.com "
            f"OR {quoted} site:news.ycombinator.com)",
        ),
        (
            "GitHub y GitLab",
            f"({quoted} site:github.com OR {quoted} site:gitlab.com)",
        ),
        (
            "Web y noticias",
            f"{quoted} (noticias OR news OR entrevista OR mencion)",
        ),
        (
            "Menciones fuera de perfiles",
            f"{quoted} -site:linkedin.com -site:x.com -site:instagram.com "
            "-site:facebook.com -site:tiktok.com",
        ),
    ]
    return [
        {"label": label, "query": query, "links": _engine_links(query)}
        for label, query in templates
    ]


def _text(value) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", str(value or "")))).strip()


def _clip(value: str, limit: int = MAX_SNIPPET) -> str:
    text = _text(value)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _iso_timestamp(value) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat(
                timespec="seconds"
            )
        except (ValueError, OverflowError, OSError):
            return ""
    return str(value)


def _matches(alias: str, *values: str) -> bool:
    needle = alias.casefold()
    return any(needle in str(value or "").casefold() for value in values)


def _result(
    *,
    platform: str,
    kind: str,
    title: str,
    url: str,
    snippet: str = "",
    date: str = "",
    confidence: str = "media",
    query: str = "",
) -> dict:
    return {
        "platform": platform,
        "kind": kind,
        "title": _clip(title, 220),
        "url": str(url or ""),
        "snippet": _clip(snippet),
        "date": _iso_timestamp(date),
        "confidence": confidence,
        "query": query,
    }


def parse_github_users(payload, alias: str, *, allow_partial: bool = False) -> list[dict]:
    """Filtra sólo el login exacto para no convertir homónimos en evidencia."""
    items = payload.get("items") if isinstance(payload, dict) else None
    results = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        login = str(item.get("login") or "").strip()
        exact = bool(login) and login.casefold() == clean_alias(alias).casefold()
        if not login or (not exact and not allow_partial):
            continue
        results.append(
            _result(
                platform="GitHub",
                kind="profile",
                title=f"@{login}",
                url=str(item.get("html_url") or f"https://github.com/{login}"),
                snippet=(
                    f"Perfil público de GitHub ({item.get('type') or 'User'})."
                    if exact
                    else "Coincidencia de nombre en GitHub; verificar identidad."
                ),
                confidence="alta" if exact else "media",
                query=alias,
            )
        )
    return results


def parse_github_profile(payload, alias: str) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    login = str(payload.get("login") or "").strip()
    if not login or login.casefold() != clean_alias(alias).casefold():
        return []
    name = str(payload.get("name") or "").strip()
    bio = str(payload.get("bio") or "").strip()
    title = f"{name} (@{login})" if name else f"@{login}"
    return [
        _result(
            platform="GitHub",
            kind="profile",
            title=title,
            url=str(payload.get("html_url") or f"https://github.com/{login}"),
            snippet=bio or "Perfil público de GitHub.",
            date=payload.get("created_at"),
            confidence="alta",
            query=alias,
        )
    ]


def parse_gitlab_users(payload, alias: str) -> list[dict]:
    users = payload if isinstance(payload, list) else []
    results = []
    for user in users:
        if not isinstance(user, dict):
            continue
        username = str(user.get("username") or "").strip()
        if not username or username.casefold() != clean_alias(alias).casefold():
            continue
        name = str(user.get("name") or "").strip()
        results.append(
            _result(
                platform="GitLab",
                kind="profile",
                title=f"{name} (@{username})" if name else f"@{username}",
                url=str(user.get("web_url") or f"https://gitlab.com/{username}"),
                snippet=str(user.get("bio") or "Perfil público de GitLab."),
                confidence="alta",
                query=alias,
            )
        )
    return results


def parse_hackernews(payload, alias: str) -> list[dict]:
    hits = payload.get("hits") if isinstance(payload, dict) else None
    results = []
    for hit in hits or []:
        if not isinstance(hit, dict):
            continue
        title = str(hit.get("title") or "")
        story = str(hit.get("story_text") or "")
        comment = str(hit.get("comment_text") or "")
        author = str(hit.get("author") or "")
        if not _matches(alias, title, story, comment, author):
            continue
        object_id = str(hit.get("objectID") or "")
        url = str(hit.get("url") or "")
        if not url and object_id:
            url = f"https://news.ycombinator.com/item?id={object_id}"
        results.append(
            _result(
                platform="Hacker News",
                kind="mention",
                title=title or f"Comentario de @{author or 'usuario'}",
                url=url,
                snippet=comment or story or title,
                date=hit.get("created_at"),
                confidence="media",
                query=alias,
            )
        )
    return results


def parse_stackexchange(payload, alias: str) -> list[dict]:
    items = payload.get("items") if isinstance(payload, dict) else None
    results = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        body = str(item.get("body") or "")
        owner = item.get("owner") or {}
        owner_name = str(owner.get("display_name") or "") if isinstance(owner, dict) else ""
        if not _matches(alias, title, body, owner_name):
            continue
        results.append(
            _result(
                platform="Stack Overflow",
                kind="mention",
                title=title or "Publicación de Stack Overflow",
                url=str(item.get("link") or ""),
                snippet=body or title,
                date=item.get("creation_date"),
                confidence="media",
                query=alias,
            )
        )
    return results


def parse_mastodon(payload, alias: str) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    results = []
    for account in payload.get("accounts") or []:
        if not isinstance(account, dict):
            continue
        username = str(account.get("username") or "").strip()
        display = str(account.get("display_name") or "").strip()
        if not _matches(alias, username, display):
            continue
        results.append(
            _result(
                platform="Mastodon",
                kind="profile",
                title=f"{display} (@{username})" if display else f"@{username}",
                url=str(account.get("url") or ""),
                snippet=str(account.get("note") or ""),
                confidence="media",
                query=alias,
            )
        )
    for status in payload.get("statuses") or []:
        if not isinstance(status, dict):
            continue
        content = str(status.get("content") or "")
        account = status.get("account") or {}
        username = str(account.get("username") or "") if isinstance(account, dict) else ""
        if not _matches(alias, content, username):
            continue
        results.append(
            _result(
                platform="Mastodon",
                kind="mention",
                title=f"Publicación de @{username or 'usuario'}",
                url=str(status.get("url") or status.get("uri") or ""),
                snippet=content,
                date=status.get("created_at"),
                confidence="media",
                query=alias,
            )
        )
    return results


def dedupe_results(results: list[dict]) -> list[dict]:
    """Deduplica por URL y prefiere perfiles sobre menciones."""
    best: dict[str, dict] = {}
    for item in results:
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        key = url.rstrip("/").casefold()
        current = best.get(key)
        if current is None or (
            current.get("kind") != "profile" and item.get("kind") == "profile"
        ):
            best[key] = item
    ordered = sorted(
        best.values(),
        key=lambda item: (
            0 if item.get("kind") == "profile" else 1,
            0 if item.get("confidence") == "alta" else 1,
            str(item.get("platform")),
            str(item.get("title")),
        ),
    )
    return ordered[:MAX_RESULTS]


def summarize(results: list[dict]) -> dict[str, int]:
    return {
        "results": len(results),
        "profiles": sum(1 for item in results if item.get("kind") == "profile"),
        "mentions": sum(1 for item in results if item.get("kind") == "mention"),
        "platforms": len({item.get("platform") for item in results if item.get("platform")}),
    }
