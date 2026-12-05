"""Email Intelligence: MX, SPF, DMARC, DKIM, Gravatar y typos."""

from __future__ import annotations

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor

from ...core import doh
from ...core.errors import CancelledError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module

DISPOSABLE = {
    "10minutemail.com", "guerrillamail.com", "guerrillamail.net", "mailinator.com",
    "tempmail.com", "temp-mail.org", "throwawaymail.com", "yopmail.com",
    "sharklasers.com", "getnada.com", "dispostable.com", "trashmail.com",
    "fakeinbox.com", "maildrop.cc", "mintemail.com", "spamgourmet.com",
    "mohmal.com", "emailondeck.com", "burnermail.io", "tempail.com",
    "mailnesia.com", "mytemp.email", "tempr.email", "discard.email",
}

TYPO_MAP = {
    "gmial.com": "gmail.com", "gmail.con": "gmail.com", "gmail.co": "gmail.com",
    "gnail.com": "gmail.com", "gmaill.com": "gmail.com",
    "hotmai.com": "hotmail.com", "hotmail.con": "hotmail.com", "hotmial.com": "hotmail.com",
    "outlok.com": "outlook.com", "outlook.con": "outlook.com",
    "yahoo.con": "yahoo.com", "yaho.com": "yahoo.com",
    "icloud.con": "icloud.com", "protonmai.com": "protonmail.com",
}

DKIM_SELECTORS = ["default", "google", "selector1", "selector2", "k1", "mail", "s1", "s2", "dkim"]


def _mx(records: list[str]) -> list[dict]:
    parsed = []
    for record in records:
        parts = record.split()
        if len(parts) == 2 and parts[0].isdigit():
            parsed.append({"priority": int(parts[0]), "host": parts[1].rstrip(".")})
        else:
            parsed.append({"priority": 0, "host": record.rstrip(".")})
    return sorted(parsed, key=lambda item: item["priority"])


def _spf(records: list[str]) -> dict:
    record = next((value for value in records if value.lower().startswith("v=spf1")), "")
    if not record:
        return {"found": False, "record": "", "all": "", "lookups": 0, "warnings": ["Sin registro SPF."]}
    tokens = record.split()[1:]
    all_mechanism = ""
    lookups = 0
    for token in tokens:
        clean = token.lstrip("+-~?")
        if clean.lower() == "all":
            all_mechanism = token
        if re.match(r"^(include:|a$|a:|mx$|mx:|ptr$|ptr:|exists:|redirect=)", clean, re.I):
            lookups += 1
    warnings = []
    if all_mechanism.startswith("+"):
        warnings.append("SPF termina en +all: permite a cualquiera enviar como el dominio.")
    elif not all_mechanism:
        warnings.append("SPF no define un mecanismo 'all'.")
    elif all_mechanism.startswith("?"):
        warnings.append("SPF usa ?all (neutral): poca protección.")
    elif all_mechanism.startswith("~"):
        warnings.append("SPF usa ~all (softfail): se recomienda -all.")
    if lookups > 10:
        warnings.append(f"SPF supera 10 lookups ({lookups}).")
    return {
        "found": True,
        "record": record,
        "all": all_mechanism,
        "lookups": lookups,
        "warnings": warnings,
    }


def _dmarc(records: list[str]) -> dict:
    record = next((value for value in records if value.lower().startswith("v=dmarc1")), "")
    if not record:
        return {"found": False, "record": "", "policy": "", "warnings": ["Sin registro DMARC."]}
    tags = {}
    for part in record.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            tags[key.strip().lower()] = value.strip()
    policy = tags.get("p", "")
    warnings = []
    if policy == "none":
        warnings.append("DMARC en p=none: solo monitoriza.")
    if not tags.get("rua"):
        warnings.append("DMARC sin reportes (rua).")
    return {
        "found": True,
        "record": record,
        "policy": policy,
        "subdomain_policy": tags.get("sp", ""),
        "pct": tags.get("pct", "100"),
        "rua": tags.get("rua", ""),
        "ruf": tags.get("ruf", ""),
        "alignment": {"dkim": tags.get("adkim", "r"), "spf": tags.get("aspf", "r")},
        "warnings": warnings,
    }


def _gravatar_photo(entry: dict) -> str:
    thumbnail = str(entry.get("thumbnailUrl") or "").strip()
    if thumbnail.startswith("https://"):
        return thumbnail
    photos = entry.get("photos")
    if isinstance(photos, list):
        preferred = [
            photo for photo in photos
            if isinstance(photo, dict) and str(photo.get("type") or "").lower() == "thumbnail"
        ]
        for photo in preferred + [item for item in photos if item not in preferred]:
            if not isinstance(photo, dict):
                continue
            candidate = str(photo.get("value") or "").strip()
            if candidate.startswith("https://"):
                return candidate
    return ""


def _gravatar_profile(entry: dict) -> dict:
    name_block = entry.get("name") if isinstance(entry.get("name"), dict) else {}
    formatted_name = str(name_block.get("formatted") or "").strip()
    display_name = str(entry.get("displayName") or "").strip() or formatted_name
    profile_url = str(entry.get("profileUrl") or "").strip()

    accounts = []
    raw_accounts = entry.get("accounts")
    if isinstance(raw_accounts, list):
        for account in raw_accounts:
            if not isinstance(account, dict):
                continue
            url = str(account.get("url") or "").strip()
            domain = str(account.get("domain") or account.get("shortname") or "").strip()
            username = str(account.get("username") or "").strip()
            if not (url or domain or username):
                continue
            accounts.append(
                {
                    "domain": domain,
                    "username": username,
                    "name": str(account.get("display") or domain).strip(),
                    "url": url,
                    "verified": str(account.get("verified") or "").strip().lower() == "true",
                }
            )

    links = []
    raw_urls = entry.get("urls")
    if isinstance(raw_urls, list):
        for item in raw_urls:
            if not isinstance(item, dict):
                continue
            value = str(item.get("value") or "").strip()
            if value.startswith("https://"):
                links.append({"title": str(item.get("title") or "").strip(), "url": value})

    return {
        "url": profile_url if profile_url.startswith("https://") else "",
        "avatar": _gravatar_photo(entry),
        "name": display_name,
        "username": str(entry.get("preferredUsername") or "").strip(),
        "about": str(entry.get("aboutMe") or "").strip(),
        "location": str(entry.get("currentLocation") or "").strip(),
        "job_title": str(entry.get("jobTitle") or "").strip(),
        "company": str(entry.get("company") or "").strip(),
        "accounts": accounts,
        "links": links,
    }


def _gravatar(ctx: ModuleContext, email: str) -> dict:
    digest = hashlib.md5(email.strip().lower().encode("utf-8")).hexdigest()
    avatar_url = f"https://www.gravatar.com/avatar/{digest}?d=404&s=200"
    empty = {
        "found": False,
        "url": "",
        "profile": False,
        "avatar": "",
        "name": "",
        "username": "",
        "about": "",
        "location": "",
        "job_title": "",
        "company": "",
        "accounts": [],
        "links": [],
    }

    avatar_found = False
    try:
        response = ctx.client.fetch(
            avatar_url, timeout=ctx.request_timeout(8), cancel=ctx.cancel, max_bytes=4096
        )
        avatar_found = response.status == 200
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        avatar_found = False

    profile: dict = {}
    try:
        profile_response = ctx.client.fetch(
            f"https://www.gravatar.com/{digest}.json",
            timeout=ctx.request_timeout(8),
            cancel=ctx.cancel,
            max_bytes=65_536,
            retries=0,
        )
        if profile_response.status == 200:
            payload = profile_response.json()
            entries = payload.get("entry") if isinstance(payload, dict) else None
            entry = entries[0] if isinstance(entries, list) and entries else None
            if isinstance(entry, dict):
                profile = _gravatar_profile(entry)
    except CancelledError:
        raise
    except Exception:  # noqa: BLE001
        profile = {}

    if not avatar_found and not profile:
        return empty

    avatar = profile.get("avatar") or (avatar_url if avatar_found else "")
    has_profile = bool(profile.get("url") or profile.get("name"))
    return {
        **empty,
        "found": bool(avatar or has_profile),
        "url": profile.get("url") or avatar,
        "profile": has_profile,
        "avatar": avatar,
        **{key: profile.get(key, empty[key]) for key in (
            "name", "username", "about", "location", "job_title", "company", "accounts", "links"
        )},
    }


def _security(mx: list[dict], spf: dict, dmarc: dict, dkim: list[dict], disposable: bool) -> tuple[list[dict], int, str]:
    checks: list[dict] = []

    def add(name: str, points: int, max_points: int, present: bool, detail: str = "") -> None:
        checks.append(
            {
                "name": name,
                "present": present,
                "points": points,
                "max_points": max_points,
                "detail": detail,
            }
        )

    add("MX", 20 if mx else 0, 20, bool(mx), f"{len(mx)} registro{'s' if len(mx) != 1 else ''}" if mx else "Sin MX")
    spf_points = 0
    spf_detail = "Sin SPF"
    if spf.get("found"):
        spf_points = 20
        spf_detail = "SPF presente"
        if spf.get("all", "").startswith("-"):
            spf_points += 5
            spf_detail += " con -all"
        elif spf.get("all", "").startswith("~"):
            spf_points += 2
            spf_detail += " con ~all"
    add("SPF", spf_points, 25, bool(spf.get("found")), spf_detail)
    dmarc_points = 0
    dmarc_detail = "Sin DMARC"
    if dmarc.get("found"):
        dmarc_points = 25
        policy = dmarc.get("policy", "")
        dmarc_detail = f"DMARC p={policy or 'none'}"
        if policy == "reject":
            dmarc_points += 5
        elif policy == "quarantine":
            dmarc_points += 3
    add("DMARC", dmarc_points, 30, bool(dmarc.get("found")), dmarc_detail)
    add("DKIM", 20 if dkim else 0, 20, bool(dkim), f"{len(dkim)} selector{'es' if len(dkim) != 1 else ''}" if dkim else "Sin DKIM")
    add(
        "No desechable",
        0 if disposable else 5,
        5,
        not disposable,
        "Dominio desechable" if disposable else "Dominio permanente",
    )

    score = min(sum(check["points"] for check in checks), 100)
    if score >= 90:
        grade = "A"
    elif score >= 75:
        grade = "B"
    elif score >= 60:
        grade = "C"
    elif score >= 40:
        grade = "D"
    else:
        grade = "E"
    return checks, score, grade


@register_module(
    name="email",
    label="Email Intelligence",
    description="MX, SPF, DMARC, DKIM, Gravatar, desechables y typos.",
    target_types={"email"},
    timeout=60,
    options=("dkim_selector",),
)
def run(ctx: ModuleContext) -> ModuleResult:
    email = ctx.target.value
    local, domain = email.rsplit("@", 1)
    errors: list[dict] = []
    sources: list[Source] = []
    warnings: list[str] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            "MX": pool.submit(doh.query, ctx.client, domain, "MX", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
            "TXT": pool.submit(doh.query, ctx.client, domain, "TXT", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
            "A": pool.submit(doh.query, ctx.client, domain, "A", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
            "NS": pool.submit(doh.query, ctx.client, domain, "NS", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
            "_dmarc": pool.submit(doh.query, ctx.client, f"_dmarc.{domain}", "TXT", timeout=ctx.request_timeout(8), cancel=ctx.cancel),
        }
        answers = {}
        for key, future in futures.items():
            try:
                answers[key] = future.result()
            except CancelledError:
                for pending in futures.values():
                    pending.cancel()
                raise

        selector = ctx.options.get("dkim_selector")
        selectors = [selector] if selector else DKIM_SELECTORS
        dkim_futures = {
            name: pool.submit(
                doh.query,
                ctx.client,
                f"{name}._domainkey.{domain}",
                "TXT",
                timeout=ctx.request_timeout(8),
                cancel=ctx.cancel,
            )
            for name in selectors
        }
        dkim_answers = {}
        for key, future in dkim_futures.items():
            try:
                dkim_answers[key] = future.result()
            except CancelledError:
                for pending in dkim_futures.values():
                    pending.cancel()
                raise

        gravatar_info = _gravatar(ctx, email)

    for key, answer in answers.items():
        if answer.provider:
            sources.append(Source(name=answer.provider, url=answer.url or ""))
        if answer.error:
            errors.append({"code": "dns_error", "message": f"{key}: {answer.error}"})

    mx = _mx([item["value"] for item in answers["MX"].records])
    spf = _spf([item["value"] for item in answers["TXT"].records])
    dmarc = _dmarc([item["value"] for item in answers["_dmarc"].records])
    dkim = []
    for name, answer in dkim_answers.items():
        if answer.error:
            continue
        values = [
            item["value"]
            for item in answer.records
            if "v=dkim1" in item["value"].lower() or "p=" in item["value"].lower()
        ]
        if values:
            dkim.append({"selector": name, "record": values[0]})

    warnings.extend(spf.get("warnings", []))
    warnings.extend(dmarc.get("warnings", []))
    if not mx:
        warnings.append("Sin MX: el dominio probablemente no reciba correo.")
    if not dkim:
        warnings.append("No se detectó DKIM en los selectores consultados.")
    if domain in DISPOSABLE:
        warnings.append("Dominio de correo desechable/temporal.")

    suggestions = []
    if domain in TYPO_MAP:
        suggestions.append(f"¿Quisiste decir {local}@{TYPO_MAP[domain]}?")
    if domain.startswith("www."):
        suggestions.append("Los emails no suelen usar el prefijo www.")

    provider_errors = [key for key, answer in answers.items() if answer.error]
    if provider_errors and not any(answer.provider for answer in answers.values()):
        return ModuleResult.failure(
            module="email",
            target=email,
            target_type=ctx.target.type.value,
            code="dns_unavailable",
            message="Ningún proveedor DNS respondió.",
            data={"email": email, "mx": mx},
            sources=sources,
            warnings=warnings,
        )

    security_checks, security_score, security_grade = _security(
        mx, spf, dmarc, dkim, domain in DISPOSABLE
    )
    data = {
        "email": email,
        "local": local,
        "domain": domain,
        "valid_syntax": True,
        "mx": mx,
        "spf": spf,
        "dmarc": dmarc,
        "dkim": dkim,
        "gravatar": gravatar_info["found"],
        "gravatar_url": gravatar_info["url"],
        "gravatar_profile": gravatar_info["profile"],
        "gravatar_avatar": gravatar_info["avatar"],
        "gravatar_name": gravatar_info["name"],
        "gravatar_username": gravatar_info["username"],
        "gravatar_about": gravatar_info["about"],
        "gravatar_location": gravatar_info["location"],
        "gravatar_job": gravatar_info["job_title"],
        "gravatar_company": gravatar_info["company"],
        "gravatar_accounts": gravatar_info["accounts"],
        "gravatar_links": gravatar_info["links"],
        "security_checks": security_checks,
        "security_score": security_score,
        "security_grade": security_grade,
        "disposable": domain in DISPOSABLE,
        "deliverability": "probable" if mx else "dudosa",
        "domain_addresses": [item["value"] for item in answers["A"].records],
        "nameservers": [item["value"].rstrip(".") for item in answers["NS"].records],
        "suggestions": suggestions,
        "warnings": warnings,
    }
    if errors:
        return ModuleResult.partial(
            module="email",
            target=email,
            target_type=ctx.target.type.value,
            data=data,
            sources=sources,
            warnings=warnings,
            errors=errors,
        )
    return ModuleResult.ok(
        module="email",
        target=email,
        target_type=ctx.target.type.value,
        data=data,
        sources=sources,
        warnings=warnings,
    )
