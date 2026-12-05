"""GitHub: perfiles, repositorios, organizaciones, actividad y forks."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from urllib.parse import quote

from ...core.countries import country_from_profile
from ...core.errors import CancelledError, RateLimitedError, UpstreamError, ValidationError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from ...security.validators import normalize_github_username

API = "https://api.github.com"


def _headers(ctx: ModuleContext) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = ctx.settings.github_token if ctx.settings else ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get(ctx: ModuleContext, path: str):
    url = API + path
    try:
        data, response = ctx.client.get_json(
            url,
            headers=_headers(ctx),
            timeout=ctx.request_timeout(15),
            cancel=ctx.cancel,
        )
    except CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpstreamError(f"GitHub API: {exc}") from exc

    rate = {
        "limit": response.header("x-ratelimit-limit"),
        "remaining": response.header("x-ratelimit-remaining"),
        "reset": response.header("x-ratelimit-reset"),
    }
    if response.status == 404:
        return None, response, rate
    if response.status == 403 and response.header("x-ratelimit-remaining") == "0":
        reset = response.header("x-ratelimit-reset")
        moment = ""
        if reset and reset.isdigit():
            moment = datetime.fromtimestamp(int(reset), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        raise RateLimitedError(
            "Límite de la API de GitHub agotado"
            + (f" (se restablece {moment})" if moment else "")
            + ". Configura GITHUB_TOKEN para ampliarlo."
        )
    if response.status != 200 or data is None:
        detail = ""
        try:
            payload = response.json()
            if isinstance(payload, dict):
                detail = str(payload.get("message") or "")
        except (ValueError, TypeError):
            detail = ""
        message = f"GitHub API devolvió HTTP {response.status}."
        if detail:
            message += f" {detail}"
        raise UpstreamError(message)
    return data, response, rate


def _optional(ctx: ModuleContext, path: str, label: str, issues: list[dict]) -> object | None:
    for attempt in range(2):
        try:
            data, _, _ = _get(ctx, path)
            return data
        except RateLimitedError as exc:
            issues.append({"code": "rate_limited", "message": f"{label}: {exc}"})
            return None
        except UpstreamError as exc:
            message = str(exc)
            if attempt == 0 and ("HTTP 429" in message or "HTTP 5" in message):
                time.sleep(1.0)
                continue
            issues.append({"code": "partial_source", "message": f"{label}: {message}"})
            return None
    return None


def _repo_summary(repo: dict) -> dict:
    return {
        "name": repo.get("full_name") or repo.get("name", ""),
        "description": repo.get("description") or "",
        "url": repo.get("html_url", ""),
        "language": repo.get("language") or "",
        "stars": repo.get("stargazers_count", 0),
        "forks": repo.get("forks_count", 0),
        "open_issues": repo.get("open_issues_count", 0),
        "fork": bool(repo.get("fork")),
        "archived": bool(repo.get("archived")),
        "created": repo.get("created_at", ""),
        "updated": repo.get("updated_at", ""),
        "pushed": repo.get("pushed_at", ""),
        "topics": (repo.get("topics") or [])[:8],
    }


def _emails_from_events(events: list) -> list[str]:
    emails = set()
    for event in events or []:
        payload = event.get("payload") or {}
        for commit in payload.get("commits") or []:
            author = commit.get("author") or {}
            email = str(author.get("email") or "").lower()
            if email:
                emails.add(email)
    return sorted(emails)


def _user_mode(ctx: ModuleContext, username: str):
    issues: list[dict] = []
    profile, _response, rate = _get(ctx, f"/users/{quote(username)}")
    if profile is None:
        return None, issues

    repos = _optional(
        ctx, f"/users/{quote(username)}/repos?per_page=100&sort=updated", "repos", issues
    )
    orgs = _optional(ctx, f"/users/{quote(username)}/orgs?per_page=50", "organizaciones", issues)
    gists = _optional(ctx, f"/users/{quote(username)}/gists?per_page=30", "gists", issues)
    events = _optional(
        ctx, f"/users/{quote(username)}/events/public?per_page=100", "actividad", issues
    )

    summaries = [_repo_summary(repo) for repo in (repos or [])]
    originals = [repo for repo in summaries if not repo["fork"]]
    forked = [repo for repo in summaries if repo["fork"]]
    languages: dict[str, int] = {}
    for repo in summaries:
        if repo["language"]:
            languages[repo["language"]] = languages.get(repo["language"], 0) + 1

    location = str(profile.get("location") or "")
    country = country_from_profile({"location": location}) or {}
    data = {
        "query": username,
        "mode": "user",
        "profile": {
            "login": profile.get("login", ""),
            "name": profile.get("name") or "",
            "bio": profile.get("bio") or "",
            "company": profile.get("company") or "",
            "blog": profile.get("blog") or "",
            "location": location,
            "country": country.get("country", ""),
            "country_code": country.get("country_code", ""),
            "country_es": country.get("country_es", ""),
            "email": profile.get("email") or "",
            "twitter": profile.get("twitter_username") or "",
            "avatar": profile.get("avatar_url", ""),
            "url": profile.get("html_url", ""),
            "created": profile.get("created_at", ""),
            "updated": profile.get("updated_at", ""),
            "type": profile.get("type", ""),
            "hireable": profile.get("hireable"),
        },
        "stats": {
            "public_repos": profile.get("public_repos", 0),
            "public_gists": profile.get("public_gists", 0),
            "followers": profile.get("followers", 0),
            "following": profile.get("following", 0),
            "total_stars": sum(repo["stars"] for repo in summaries),
            "original_repos": len(originals),
            "forked_repos": len(forked),
        },
        "languages": dict(sorted(languages.items(), key=lambda item: item[1], reverse=True)),
        "repos": sorted(originals, key=lambda repo: repo["stars"], reverse=True)[:20],
        "forks": {
            "count": len(forked),
            "items": sorted(forked, key=lambda repo: repo["updated"], reverse=True)[:20],
        },
        "organizations": [org.get("login") for org in (orgs or [])][:30],
        "gists": [
            {
                "id": gist.get("id"),
                "description": gist.get("description") or "",
                "url": gist.get("html_url", ""),
            }
            for gist in (gists or [])
        ][:15],
        "emails": _emails_from_events(events or []),
        "activity": [
            {
                "type": event.get("type"),
                "created": event.get("created_at"),
                "repo": (event.get("repo") or {}).get("name", ""),
            }
            for event in (events or [])[:20]
        ],
        "rate_limit": rate,
    }
    return data, issues


def _repo_mode(ctx: ModuleContext, owner: str, name: str):
    issues: list[dict] = []
    repo, _response, rate = _get(ctx, f"/repos/{quote(owner)}/{quote(name)}")
    if repo is None:
        return None, issues

    forks = _optional(
        ctx,
        f"/repos/{quote(owner)}/{quote(name)}/forks?per_page=100&sort=newest",
        "forks",
        issues,
    )
    if not forks and int(repo.get("forks_count") or 0) > 0:
        forks = _optional(
            ctx,
            f"/repos/{quote(owner)}/{quote(name)}/forks?per_page=30&sort=stargazers",
            "forks (segundo intento)",
            issues,
        )
    contributors = _optional(
        ctx,
        f"/repos/{quote(owner)}/{quote(name)}/contributors?per_page=30",
        "contributors",
        issues,
    )
    commits = _optional(
        ctx,
        f"/repos/{quote(owner)}/{quote(name)}/commits?per_page=50",
        "commits",
        issues,
    )

    fork_items = []
    for fork in forks or []:
        owner_info = fork.get("owner") or {}
        fork_items.append(
            {
                "owner": owner_info.get("login", ""),
                "url": fork.get("html_url", ""),
                "created": fork.get("created_at", ""),
                "updated": fork.get("updated_at", ""),
                "pushed": fork.get("pushed_at", ""),
                "stars": fork.get("stargazers_count", 0),
                "forks": fork.get("forks_count", 0),
                "open_issues": fork.get("open_issues_count", 0),
                "default_branch": fork.get("default_branch", ""),
            }
        )

    emails = set()
    for commit in commits or []:
        for key in ("author", "committer"):
            author = commit.get(key) or {}
            email = str(author.get("email") or "").lower()
            if email:
                emails.add(email)

    data = {
        "query": f"{owner}/{name}",
        "mode": "repo",
        "repo": {
            **_repo_summary(repo),
            "full_name": repo.get("full_name", ""),
            "default_branch": repo.get("default_branch", ""),
            "network_count": repo.get("network_count", 0),
            "subscribers": repo.get("subscribers_count", 0),
            "license": (repo.get("license") or {}).get("spdx_id", ""),
            "homepage": repo.get("homepage") or "",
            "owner": (repo.get("owner") or {}).get("login", ""),
            "is_fork": bool(repo.get("fork")),
        },
        "stats": {
            "forks": repo.get("forks_count", 0),
            "network": repo.get("network_count", 0),
            "stars": repo.get("stargazers_count", 0),
            "watchers": repo.get("subscribers_count", 0),
            "open_issues": repo.get("open_issues_count", 0),
        },
        "forks": {
            "count": repo.get("forks_count", 0),
            "returned": len(fork_items),
            "items": fork_items[:30],
            "top_by_stars": sorted(fork_items, key=lambda item: item["stars"], reverse=True)[:10],
        },
        "contributors": [
            {
                "login": item.get("login", ""),
                "contributions": item.get("contributions", 0),
                "url": item.get("html_url", ""),
            }
            for item in (contributors or [])[:20]
            if item.get("login")
        ],
        "emails": sorted(emails),
        "rate_limit": rate,
    }
    return data, issues


@register_module(
    name="github",
    label="GitHub / Forks",
    description="Perfil, repos, organizaciones, actividad, contributors, emails y forks.",
    target_types={"username", "github_repo"},
    timeout=60,
)
def run(ctx: ModuleContext) -> ModuleResult:
    warnings: list[str] = []
    issues: list[dict] = []
    try:
        if ctx.target.type.value == "github_repo":
            owner, name = ctx.target.value.split("/", 1)
            data, issues = _repo_mode(ctx, owner, name)
        else:
            username = normalize_github_username(ctx.target.value)
            data, issues = _user_mode(ctx, username)
    except RateLimitedError as exc:
        return ModuleResult.failure(
            module="github",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="rate_limited",
            message=str(exc),
        )
    except (UpstreamError, ValidationError, ValueError) as exc:
        return ModuleResult.failure(
            module="github",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="github_error",
            message=str(exc),
        )

    if data is None:
        return ModuleResult.failure(
            module="github",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="not_found",
            message="GitHub no encontró el usuario o repositorio.",
        )

    if not (ctx.settings and ctx.settings.github_token):
        warnings.append("Sin token: límite de 60 peticiones por hora.")
    if data.get("mode") == "repo" and data["forks"]["count"] > data["forks"]["returned"]:
        warnings.append(
            f"Se listan {data['forks']['returned']} de {data['forks']['count']} forks."
        )

    source_url = (
        data["profile"]["url"] if data.get("mode") == "user" else data["repo"]["url"]
    )
    if issues:
        warnings.append("Algunas fuentes de GitHub no estuvieron disponibles.")
        return ModuleResult.partial(
            module="github",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data=data,
            sources=[Source(name="GitHub API", url=source_url or API)],
            warnings=warnings,
            errors=issues,
        )
    return ModuleResult.ok(
        module="github",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data=data,
        sources=[Source(name="GitHub API", url=source_url or API)],
        warnings=warnings,
    )
