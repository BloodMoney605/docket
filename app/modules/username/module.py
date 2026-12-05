"""Username Intelligence con comprobación por sitio."""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from ...core.countries import country_from_code, country_from_profile, country_from_text
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from .sites import SITES

MAX_BYTES = 180_000
INSTAGRAM_CRAWLER_UA = (
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
)


def _instagram_profile(user_obj: dict) -> dict:
    followers = (user_obj.get("edge_followed_by") or {}).get("count")
    if followers is None:
        followers = user_obj.get("follower_count")
    following = (user_obj.get("edge_follow") or {}).get("count")
    if following is None:
        following = user_obj.get("following_count")
    posts = (user_obj.get("edge_owner_to_timeline_media") or {}).get("count")
    if posts is None:
        posts = user_obj.get("media_count")
    name = str(user_obj.get("full_name") or "").strip()
    return {
        "name": name or str(user_obj.get("username") or ""),
        "username": str(user_obj.get("username") or ""),
        "avatar": str(user_obj.get("profile_pic_url_hd") or user_obj.get("profile_pic_url") or ""),
        "bio": str(user_obj.get("biography") or ""),
        "followers": followers,
        "following": following,
        "posts": posts,
        "verified": bool(user_obj.get("is_verified")),
        "private": bool(user_obj.get("is_private")),
    }


def _instagram_facts(profile: dict) -> str:
    facts = [
        profile.get("name", ""),
        f"{profile['followers']} seguidores" if profile.get("followers") is not None else "",
        "verificado" if profile.get("verified") else "",
    ]
    return " · ".join(part for part in facts if part)


def _instagram_html(ctx: ModuleContext, username: str, entry: dict) -> dict | None:
    """Fallback con la vista HTML que Instagram sirve a rastreadores públicos."""
    try:
        response = ctx.client.fetch(
            f"https://www.instagram.com/{urllib.parse.quote(username)}/",
            timeout=ctx.request_timeout(8),
            cancel=ctx.cancel,
            max_bytes=2_000_000,
            retries=0,
            headers={
                "User-Agent": INSTAGRAM_CRAWLER_UA,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            },
        )
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        return None

    body = response.text
    marker = '"xig_user_by_igid_v2":'
    marker_at = body.find(marker)
    if marker_at < 0:
        return None
    start = body.find("{", marker_at + len(marker) - 1)
    if start < 0:
        return None
    try:
        user_obj, _ = json.JSONDecoder().raw_decode(body, start)
    except (ValueError, TypeError):
        return None
    if not isinstance(user_obj, dict) or not user_obj.get("username"):
        return None

    profile = _instagram_profile(user_obj)
    entry.update(
        status=response.status,
        state="found",
        confidence="alta",
        method="HTML público Instagram",
        detail="Perfil confirmado por Instagram (HTML público) · " + _instagram_facts(profile),
        profile=profile,
    )
    return entry


def _base_entry(site: dict, url: str, status: int) -> dict:
    return {
        "site": site["name"],
        "category": site["category"],
        "url": url,
        "method": site["method"],
        "status": status,
        "state": "uncertain",
        "confidence": "baja",
        "detail": site.get("note", ""),
    }


def _enrich_profile_country(entry: dict) -> dict:
    profile = entry.get("profile")
    if not isinstance(profile, dict):
        return entry
    country = country_from_profile(profile)
    if country:
        profile.update(country)
    return entry


def _steam_profile(body: str, username: str, url: str, entry: dict) -> dict:
    """Extrae nombre, avatar y país del HTML/XML público de Steam."""
    if not body:
        return entry
    profile: dict = {
        "name": username,
        "username": username,
        "url": url,
    }
    if body.lstrip().startswith(("<?xml", "<profile")):
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            root = None
        if root is not None:
            def field(name: str) -> str:
                node = root.find(name)
                return (node.text or "").strip() if node is not None else ""

            profile["name"] = field("steamID") or username
            profile["username"] = field("customURL") or username
            profile["avatar"] = field("avatarFull") or field("avatarMedium")
            profile["bio"] = field("summary") or field("headline")
            profile["location"] = field("location")
            country = country_from_text(profile["location"]) if profile["location"] else None
            if country:
                profile.update(country)
            entry["profile"] = profile
            entry["state"] = "found"
            entry["confidence"] = "alta"
            entry["detail"] = "Perfil público de Steam confirmado por XML."
            return entry

    data = None
    marker = "g_rgProfileData"
    marker_at = body.find(marker)
    if marker_at >= 0:
        start = body.find("{", marker_at)
        if start >= 0:
            try:
                data, _ = json.JSONDecoder().raw_decode(body, start)
            except (ValueError, TypeError):
                data = None
    if isinstance(data, dict):
        profile["name"] = str(data.get("personaname") or data.get("name") or username)
        profile["avatar"] = str(data.get("avatarfull") or data.get("avatar") or "")
        profile["bio"] = str(data.get("summary") or "")
        code = str(data.get("country") or "").strip()
        country = country_from_code(code) if code else None
        if country:
            profile.update(country)
            profile["location"] = country.get("country_es") or country.get("country")
    location_match = re.search(
        r'<div[^>]+class="profile_location"[^>]*>(.*?)</div>',
        body,
        re.I | re.S,
    )
    if location_match:
        location = re.sub(r"<[^>]+>", " ", location_match.group(1))
        location = " ".join(location.split()).strip()
        if location:
            profile["location"] = location
            country = country_from_text(location)
            if country:
                profile.update(country)
    flag_match = re.search(r"/flags/([a-z]{2})\.(?:png|gif|svg)", body, re.I)
    if flag_match:
        country = country_from_code(flag_match.group(1))
        if country:
            profile.setdefault("country_code", country["country_code"])
            profile.setdefault("country", country["country"])
            profile.setdefault("country_es", country["country_es"])
    entry["profile"] = profile
    return entry


def _api_check(ctx: ModuleContext, site: dict, username: str) -> dict | None:
    profile_url = site["url"].format(u=username)
    api = site.get("api")
    user = urllib.parse.quote(username)
    urls = {
        "github": f"https://api.github.com/users/{user}",
        "gitlab": f"https://gitlab.com/api/v4/users?username={user}",
        "codeforces": f"https://codeforces.com/api/user.info?handles={user}",
        "docker": f"https://hub.docker.com/v2/users/{user}/",
        "keybase": f"https://keybase.io/_/api/1.0/user/lookup.json?username={user}",
        "mastodon": f"https://mastodon.social/api/v1/accounts/lookup?acct={user}",
        "hackernews": f"https://hacker-news.firebaseio.com/v0/user/{user}.json",
        "codeberg": f"https://codeberg.org/api/v1/users/{user}",
        "dev": f"https://dev.to/api/users/by_username?url={user}",
        "huggingface": f"https://huggingface.co/api/users/{user}/overview",
        "vimeo": f"https://vimeo.com/api/v2/{user}/info.json",
        "instagram": f"https://www.instagram.com/api/v1/users/web_profile_info/?username={user}",
        "minecraft": f"https://api.minecraftservices.com/minecraft/profile/lookup/name/{user}",
        "roblox": f"https://users.roblox.com/v1/users/search?keyword={user}&limit=10",
    }
    if api not in urls:
        return None

    headers = {"Accept": "application/json"}
    if api == "instagram":
        headers.update(
            {
                "Accept": "*/*",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
                "X-IG-App-ID": "936619743392459",
                "X-ASBD-ID": "129477",
                "X-IG-WWW-Claim": "0",
                "Referer": f"https://www.instagram.com/{user}/",
                "X-Requested-With": "XMLHttpRequest",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
            }
        )

    try:
        response = ctx.client.fetch(
            urls[api],
            timeout=ctx.request_timeout(6),
            cancel=ctx.cancel,
            max_bytes=MAX_BYTES,
            retries=0,
            headers=headers,
        )
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        if api == "instagram":
            return _instagram_html(ctx, username, _base_entry(site, profile_url, 0))
        return None

    entry = _base_entry(site, profile_url, response.status)
    try:
        payload = response.json()
    except (ValueError, TypeError):
        if api == "instagram":
            return _instagram_html(ctx, username, entry)
        return None

    if api == "github":
        if response.status == 200 and isinstance(payload, dict) and payload.get("login"):
            login = str(payload.get("login") or username)
            entry.update(
                state="found",
                confidence="alta",
                detail=f"Perfil confirmado por la API pública de GitHub (@{login}).",
                profile={
                    "name": str(payload.get("name") or login),
                    "username": login,
                    "avatar": str(payload.get("avatar_url") or ""),
                    "bio": str(payload.get("bio") or ""),
                    "location": str(payload.get("location") or ""),
                    "followers": payload.get("followers"),
                    "following": payload.get("following"),
                    "repos": payload.get("public_repos"),
                },
            )
            return entry
        if response.status == 404:
            entry.update(state="not_found", confidence="alta", detail="La API pública no encontró el usuario.")
            return entry
        # 403/429: se intenta el perfil HTML como fallback.
        return None

    if api == "gitlab":
        if response.status == 200 and isinstance(payload, list):
            if payload:
                user = payload[0] if isinstance(payload[0], dict) else {}
                entry.update(
                    state="found",
                    confidence="alta",
                    detail="Perfil confirmado por la API pública de GitLab.",
                    profile={
                        "name": str(user.get("name") or user.get("username") or username),
                        "username": str(user.get("username") or username),
                        "avatar": str(user.get("avatar_url") or ""),
                        "bio": str(user.get("bio") or ""),
                        "location": str(user.get("location") or ""),
                        "url": str(user.get("web_url") or entry.get("url") or ""),
                    },
                )
            else:
                entry.update(state="not_found", confidence="alta", detail="La API pública no encontró el usuario.")
            return entry
        if response.status in (401, 403, 429):
            entry["detail"] = f"API bloqueada o limitada (HTTP {response.status})."
            return entry
        return None

    if api == "codeforces":
        if isinstance(payload, dict) and payload.get("status") == "OK":
            users = payload.get("result") or []
            user = users[0] if users and isinstance(users[0], dict) else {}
            rating = user.get("rating")
            profile = {
                "name": " ".join(
                    item for item in (str(user.get("firstName") or ""), str(user.get("lastName") or "")) if item
                ).strip() or str(user.get("handle") or username),
                "username": str(user.get("handle") or username),
                "avatar": str(user.get("titlePhoto") or user.get("avatar") or ""),
                "bio": " ".join(
                    item for item in (str(user.get("organization") or ""), str(user.get("rank") or "")) if item
                ),
                "location": " ".join(
                    item for item in (str(user.get("city") or ""), str(user.get("country") or "")) if item
                ),
                "url": entry["url"],
            }
            entry.update(
                state="found",
                confidence="alta",
                detail=f"Perfil confirmado por Codeforces API{f' · rating {rating}' if rating else ''}.",
                profile=profile,
            )
            return entry
        if isinstance(payload, dict) and payload.get("status") == "FAILED":
            entry.update(
                state="not_found",
                confidence="alta",
                detail=str(payload.get("comment") or "Usuario no encontrado.")[:200],
            )
            return entry
        if response.status in (401, 403, 429):
            entry["detail"] = f"API bloqueada o limitada (HTTP {response.status})."
            return entry
        return None

    if api == "instagram":
        data_block = payload.get("data") if isinstance(payload, dict) else None
        user_obj = data_block.get("user") if isinstance(data_block, dict) else None
        if response.status == 200 and isinstance(user_obj, dict) and user_obj.get("username"):
            profile = _instagram_profile(user_obj)
            entry.update(
                state="found",
                confidence="alta",
                detail="Perfil confirmado por Instagram API · " + _instagram_facts(profile),
                profile=profile,
            )
            return entry
        if response.status == 200 and isinstance(data_block, dict) and user_obj is None:
            entry.update(
                state="not_found",
                confidence="alta",
                detail="Instagram no encontró el usuario.",
            )
            return entry
        # 401/403/429 u otra respuesta: se intenta la vista HTML pública.
        html_entry = _instagram_html(ctx, username, entry)
        if html_entry is not None:
            return html_entry
        return None

    if api == "roblox":
        users = payload.get("data") if isinstance(payload, dict) else None
        if response.status == 200 and isinstance(users, list):
            target = username.lower()
            match = next(
                (
                    item
                    for item in users
                    if isinstance(item, dict)
                    and str(item.get("name") or "").lower() == target
                ),
                None,
            )
            if not match:
                entry.update(
                    state="not_found",
                    confidence="alta",
                    detail="Roblox no encontró ese usuario.",
                )
                return entry
            user_id = match.get("id")
            display = str(match.get("displayName") or match.get("name") or username)
            avatar = ""
            try:
                thumb_response = ctx.client.fetch(
                    "https://thumbnails.roblox.com/v1/users/avatar-headshot"
                    f"?userIds={user_id}&size=420x420&format=Png&isCircular=false",
                    timeout=ctx.request_timeout(6),
                    cancel=ctx.cancel,
                    max_bytes=MAX_BYTES,
                    retries=0,
                    headers={"Accept": "application/json"},
                )
                if thumb_response.status == 200:
                    thumb_data = thumb_response.json().get("data") or []
                    if thumb_data:
                        avatar = str(thumb_data[0].get("imageUrl") or "")
            except CancelledError:
                raise
            except Exception:  # noqa: BLE001
                avatar = ""
            entry.update(
                state="found",
                confidence="alta",
                url=f"https://www.roblox.com/users/{user_id}/profile",
                detail=f"Perfil confirmado por Roblox API · {display} · ID {user_id}.",
                profile={
                    "name": display,
                    "username": str(match.get("name") or ""),
                    "avatar": avatar,
                    "bio": f"Roblox ID: {user_id}",
                    "id": user_id,
                    "verified": bool(match.get("hasVerifiedBadge")),
                },
            )
            return entry
        if response.status == 404:
            entry.update(
                state="not_found",
                confidence="alta",
                detail="Roblox no encontró ese usuario.",
            )
            return entry
        if response.status in (401, 403, 429):
            entry["detail"] = f"API bloqueada o limitada (HTTP {response.status})."
            return entry
        return None

    if api == "minecraft":
        if response.status == 200 and isinstance(payload, dict) and payload.get("id"):
            uuid = str(payload.get("id") or "")
            profile_name = str(payload.get("name") or username)
            entry.update(
                state="found",
                confidence="alta",
                detail=f"Perfil confirmado por Mojang API · {profile_name} · UUID {uuid}.",
                profile={
                    "name": profile_name,
                    "username": "",
                    "avatar": f"https://mc-heads.net/avatar/{uuid}/128",
                    "bio": "",
                    "uuid": uuid,
                },
            )
            return entry
        if response.status == 404:
            entry.update(
                state="not_found",
                confidence="alta",
                detail="Mojang no encontró ese nombre de Minecraft.",
            )
            return entry
        if response.status in (401, 403, 429):
            entry["detail"] = f"API bloqueada o limitada (HTTP {response.status})."
            return entry
        return None

    if response.status in (401, 403, 429):
        entry["detail"] = f"API bloqueada o limitada (HTTP {response.status})."
        return entry
    if response.status == 404:
        entry.update(state="not_found", confidence="alta", detail="La API pública no encontró el usuario.")
        return entry
    if response.status != 200:
        return None

    if api == "keybase":
        status = payload.get("status") if isinstance(payload, dict) else {}
        code = status.get("code") if isinstance(status, dict) else None
        if code == 0:
            entry.update(state="found", confidence="alta", detail="Perfil confirmado por la API de Keybase.")
            return entry
        if code == 100:
            entry.update(state="not_found", confidence="alta", detail="Keybase no encontró el usuario.")
            return entry
        return None

    if api == "hackernews":
        if payload is None:
            entry.update(state="not_found", confidence="alta", detail="Hacker News no encontró el usuario.")
            return entry
        if isinstance(payload, dict) and payload.get("id"):
            entry.update(state="found", confidence="alta", detail="Perfil confirmado por la API de Hacker News.")
            return entry
        return None

    found = False
    detail = ""
    if api == "docker":
        found = isinstance(payload, dict) and bool(payload.get("username"))
        detail = "Perfil confirmado por la API de Docker Hub."
    elif api == "mastodon":
        found = isinstance(payload, dict) and bool(payload.get("id"))
        detail = "Perfil confirmado por la API de mastodon.social."
    elif api == "codeberg":
        found = isinstance(payload, dict) and bool(payload.get("login"))
        detail = "Perfil confirmado por la API de Codeberg."
    elif api == "dev":
        found = isinstance(payload, dict) and bool(payload.get("username"))
        detail = "Perfil confirmado por la API de DEV."
    elif api == "huggingface":
        found = isinstance(payload, dict) and bool(payload.get("_id") or payload.get("name"))
        detail = "Perfil confirmado por la API de Hugging Face."
    elif api == "vimeo":
        found = isinstance(payload, dict) and bool(payload.get("id"))
        detail = "Perfil confirmado por la API de Vimeo."

    if found:
        profile: dict = {}
        if api == "mastodon" and isinstance(payload, dict):
            profile = {
                "name": str(payload.get("display_name") or payload.get("username") or username),
                "username": str(payload.get("username") or username),
                "avatar": str(payload.get("avatar") or ""),
                "bio": str(payload.get("note") or ""),
                "url": str(payload.get("url") or entry["url"]),
            }
        elif api == "codeberg" and isinstance(payload, dict):
            profile = {
                "name": str(payload.get("full_name") or payload.get("login") or username),
                "username": str(payload.get("login") or username),
                "avatar": str(payload.get("avatar_url") or ""),
                "bio": str(payload.get("description") or ""),
                "location": str(payload.get("location") or ""),
                "url": str(payload.get("website") or entry["url"]),
            }
        elif api == "dev" and isinstance(payload, dict):
            profile = {
                "name": str(payload.get("name") or payload.get("username") or username),
                "username": str(payload.get("username") or username),
                "avatar": str(payload.get("profile_image") or ""),
                "bio": str(payload.get("summary") or ""),
                "location": str(payload.get("location") or ""),
                "url": str(payload.get("website_url") or entry["url"]),
            }
        entry.update(state="found", confidence="alta", detail=detail)
        if profile:
            entry["profile"] = profile
        return entry
    return None


def _classify(site: dict, username: str, response) -> dict:
    url = site["url"].format(u=username)
    entry = _base_entry(site, url, response.status)
    if response.status in (404, 410):
        entry.update(state="not_found", confidence="alta")
        return entry
    if response.status in (401, 403, 429, 999):
        entry["detail"] = (
            f"El sitio bloquea la verificación automática (HTTP {response.status}). "
            "Abre el enlace manualmente en el navegador."
        )
        return entry
    if response.status >= 500:
        entry["detail"] = f"Error del sitio (HTTP {response.status}). Abre el enlace manualmente."
        return entry
    if 400 <= response.status < 500:
        entry.update(state="not_found", confidence="media")
        return entry

    body = response.text.lower()
    if any(marker in body for marker in site.get("not_found", [])):
        entry.update(state="not_found", confidence="media")
        return entry
    if site.get("soft"):
        entry["detail"] = (
            "Muro de login o SPA: no verificable automáticamente. "
            "Abre el enlace y confirma el perfil."
        )
        return entry
    if "login" in (response.final_url or "").lower() and "login" not in url.lower():
        entry["detail"] = "Redirige a login: abre el enlace y verifica manualmente."
        return entry

    found_markers = [str(marker).lower() for marker in site.get("found", [])]
    if found_markers:
        if any(marker in body for marker in found_markers):
            entry.update(state="found", confidence="alta")
        else:
            entry["detail"] = (
                "HTTP 200 sin el marcador esperado del perfil; "
                "abre el enlace y verifica manualmente."
            )
        return entry

    entry["detail"] = (
        "HTTP 200 no es prueba suficiente por sí solo. "
        "Abre el enlace y confirma manualmente."
    )
    return entry


@register_module(
    name="username",
    label="Username Intelligence",
    description="Presencia en más de 50 plataformas; bloqueos y muros de login se marcan inciertos.",
    target_types={"username"},
    timeout=75,
)
def run(ctx: ModuleContext) -> ModuleResult:

    def check(site: dict) -> dict:
        ctx.check_cancelled()
        if site.get("api"):
            api_entry = _api_check(ctx, site, ctx.target.value)
            if api_entry is not None:
                return _enrich_profile_country(api_entry)
        url = site["url"].format(u=ctx.target.value)
        fetch_url = site.get("xml", "").format(u=ctx.target.value) if site.get("xml") else url
        try:
            response = ctx.client.fetch(
                fetch_url,
                timeout=ctx.request_timeout(5),
                cancel=ctx.cancel,
                max_bytes=MAX_BYTES,
                headers={"Accept": "text/html,application/xhtml+xml,application/xml"},
                retries=0,
            )
            if response.status >= 500:
                time.sleep(0.5)
                response = ctx.client.fetch(
                    fetch_url,
                    timeout=ctx.request_timeout(5),
                    cancel=ctx.cancel,
                    max_bytes=MAX_BYTES,
                    headers={"Accept": "text/html,application/xhtml+xml,application/xml"},
                    retries=0,
                )
        except CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return {
                "site": site["name"],
                "category": site["category"],
                "url": url,
                "method": site["method"],
                "status": 0,
                "state": "uncertain",
                "confidence": "baja",
                "detail": f"Sin respuesta: {exc}",
            }
        entry = _classify(site, ctx.target.value, response)
        if entry.get("state") == "found" and site.get("name") == "Steam":
            entry = _steam_profile(response.text, ctx.target.value, url, entry)
        return _enrich_profile_country(entry)

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(check, SITES))

    order = {"found": 0, "uncertain": 1, "not_found": 2}
    results.sort(key=lambda item: (order.get(item["state"], 3), item["site"]))
    found = [item for item in results if item["state"] == "found"]
    uncertain = [item for item in results if item["state"] == "uncertain"]
    not_found = [item for item in results if item["state"] == "not_found"]

    sources = [
        Source(name=f"Perfil: {item['site']}", url=item["url"])
        for item in found
    ]
    warnings = [
        "Los sitios con muro de login o SPA se marcan como inciertos.",
        "Un HTTP 200 aislado no se considera prueba de existencia.",
    ]
    if len(uncertain) > len(found):
        warnings.append("Hay más sitios inciertos que confirmados; revisa los enlaces manualmente.")

    return ModuleResult.ok(
        module="username",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={
            "username": ctx.target.value,
            "checked": len(results),
            "found_count": len(found),
            "uncertain_count": len(uncertain),
            "not_found_count": len(not_found),
            "results": results,
        },
        sources=sources,
        warnings=warnings,
    )
