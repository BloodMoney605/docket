"""Generador de Google Dorks para dominios y personas."""

from __future__ import annotations

import re
import urllib.parse

from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module


def _links(query: str) -> dict:
    quoted = urllib.parse.quote_plus(query)
    return {
        "google": f"https://www.google.com/search?q={quoted}",
        "bing": f"https://www.bing.com/search?q={quoted}",
        "duckduckgo": f"https://duckduckgo.com/?q={quoted}",
    }


def _domain_dorks(domain: str) -> list[dict]:
    base = [
        ("Todo el dominio", f"site:{domain}"),
        ("Subdominios (sin www)", f"site:{domain} -www"),
        ("Documentos PDF", f"site:{domain} ext:pdf"),
        ("Hojas de cálculo", f"site:{domain} (ext:xls OR ext:xlsx OR ext:csv)"),
        ("Bases de datos y backups", f"site:{domain} (ext:sql OR ext:bak OR ext:env OR ext:log)"),
        ("Paneles de administración", f"site:{domain} inurl:admin"),
        ("Directorios indexados", f'site:{domain} intitle:"index of"'),
        ("Formularios de login", f"site:{domain} inurl:login"),
        ("Dashboards", f"site:{domain} intitle:dashboard"),
        ("Posibles credenciales", f'site:{domain} (intext:password OR intext:"api_key" OR intext:apikey)'),
        ("Documentos internos", f'site:{domain} (intext:confidential OR intext:interno OR intext:"no distribuir")'),
        ("Configuración expuesta", f"site:{domain} (ext:yml OR ext:yaml OR ext:ini OR ext:conf)"),
        ("Correos mencionados", f'site:{domain} intext:"@{domain}"'),
        ("GitHub", f'site:github.com "{domain}"'),
        ("GitLab", f'site:gitlab.com "{domain}"'),
        ("Pastebin", f'site:pastebin.com "{domain}"'),
        ("Trello", f'site:trello.com "{domain}"'),
        ("Google Docs", f'site:docs.google.com "{domain}"'),
        ("LinkedIn", f'site:linkedin.com "{domain}"'),
        ("Histórico", f"site:{domain} before:2024"),
    ]
    return [
        {"label": label, "query": query, "links": _links(query)}
        for label, query in base
    ]


def _person_dorks(target: str) -> list[dict]:
    quoted = f'"{target}"'
    base = [
        ("Búsqueda exacta", quoted),
        ("Perfiles profesionales", f'{quoted} (site:linkedin.com OR site:github.com OR site:about.me)'),
        ("Redes sociales", f'{quoted} (site:x.com OR site:instagram.com OR site:facebook.com OR site:tiktok.com)'),
        ("Email y contacto", f'{quoted} (email OR contacto OR "@")'),
        ("Documentos", f'{quoted} filetype:pdf'),
        ("Currículum", f'{quoted} (CV OR curriculum OR resume)'),
        ("Prensa", f'{quoted} (noticias OR entrevista OR prensa)'),
        ("Datos filtrados", f'{quoted} (leak OR filtrado OR dump)'),
        ("Foros", f'{quoted} (site:reddit.com OR site:stackoverflow.com)'),
        ("Teléfono", f'{quoted} (teléfono OR phone OR "+34" OR "+54")'),
        ("Organizaciones", f'{quoted} (empresa OR company OR organización)'),
        ("Variantes del nombre", " OR ".join(target.split())),
    ]
    return [
        {"label": label, "query": query, "links": _links(query)}
        for label, query in base
    ]


@register_module(
    name="dorks",
    label="Google Dorks",
    description="Consultas preparadas para dominios y personas con enlaces a buscadores.",
    target_types={"domain", "url", "email", "phone", "crypto", "username", "github_repo", "text"},
    timeout=10,
)
def run(ctx: ModuleContext) -> ModuleResult:
    value = ctx.target.value.strip()
    if not value:
        return ModuleResult.failure(
            module="dorks",
            target=value,
            target_type=ctx.target.type.value,
            code="invalid_target",
            message="El objetivo está vacío.",
        )
    looks_domain = bool(
        re.match(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$", value.lower())
        and "@" not in value
        and " " not in value
    )
    if ctx.target.type.value == "domain":
        looks_domain = True
    elif ctx.target.type.value == "url":
        host = urllib.parse.urlsplit(value).hostname or ""
        if host:
            value = host
            looks_domain = True
    dorks = _domain_dorks(value.lower()) if looks_domain else _person_dorks(value)
    return ModuleResult.ok(
        module="dorks",
        target=value,
        target_type=ctx.target.type.value,
        data={
            "target": value,
            "kind": "domain" if looks_domain else "person",
            "count": len(dorks),
            "dorks": dorks,
        },
        warnings=["Son consultas de búsqueda; no acceden a información privada por sí mismas."],
    )
