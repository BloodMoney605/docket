"""Resolución local de países ISO 3166 para perfiles OSINT.

No usa geolocalización por IP ni el país del servidor/CDN: sólo normaliza datos
explícitos que publica el perfil (por ejemplo `location` de GitHub o la
ubicación de Steam). Cuando no hay país explícito, no inventa uno.
"""

from __future__ import annotations

import re

import pycountry

HTML_TAG_RE = re.compile(r"<[^>]+>")
SPACES_RE = re.compile(r"\s+")

# Alias frecuentes en español/Latinoamérica. Para el resto se usa el nombre
# oficial inglés de pycountry y el código ISO.
SPANISH_ALIASES = {
    "russia": "RU",
    "south korea": "KR",
    "north korea": "KP",
    "united states of america": "US",
    "united states": "US",
    "great britain": "GB",
    "britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "czechia": "CZ",
    "turkiye": "TR",
    "türkiye": "TR",
    "viet nam": "VN",
    "iran": "IR",
    "syria": "SY",
    "tanzania": "TZ",
    "moldova": "MD",
    "bolivia": "BO",
    "venezuela": "VE",
    "taiwan": "TW",
    "hong kong": "HK",
    "alemania": "DE",
    "arabia saudita": "SA",
    "argelia": "DZ",
    "argentina": "AR",
    "australia": "AU",
    "austria": "AT",
    "bélgica": "BE",
    "belgica": "BE",
    "bolivia": "BO",
    "brasil": "BR",
    "canadá": "CA",
    "canada": "CA",
    "chile": "CL",
    "china": "CN",
    "colombia": "CO",
    "corea del sur": "KR",
    "costa rica": "CR",
    "cuba": "CU",
    "dinamarca": "DK",
    "ecuador": "EC",
    "egipto": "EG",
    "el salvador": "SV",
    "emiratos árabes unidos": "AE",
    "emiratos arabes unidos": "AE",
    "escocia": "GB",
    "eslovaquia": "SK",
    "eslovenia": "SI",
    "españa": "ES",
    "espana": "ES",
    "estados unidos": "US",
    "estonia": "EE",
    "filipinas": "PH",
    "finlandia": "FI",
    "francia": "FR",
    "grecia": "GR",
    "guatemala": "GT",
    "honduras": "HN",
    "hungría": "HU",
    "hungria": "HU",
    "india": "IN",
    "indonesia": "ID",
    "inglaterra": "GB",
    "irlanda": "IE",
    "islandia": "IS",
    "israel": "IL",
    "italia": "IT",
    "japón": "JP",
    "japon": "JP",
    "marruecos": "MA",
    "méxico": "MX",
    "mexico": "MX",
    "nicaragua": "NI",
    "nigeria": "NG",
    "noruega": "NO",
    "nueva zelanda": "NZ",
    "países bajos": "NL",
    "paises bajos": "NL",
    "panamá": "PA",
    "panama": "PA",
    "paraguay": "PY",
    "perú": "PE",
    "peru": "PE",
    "polonia": "PL",
    "portugal": "PT",
    "reino unido": "GB",
    "república dominicana": "DO",
    "republica dominicana": "DO",
    "república checa": "CZ",
    "republica checa": "CZ",
    "rusia": "RU",
    "sudáfrica": "ZA",
    "sudafrica": "ZA",
    "suecia": "SE",
    "suiza": "CH",
    "turquía": "TR",
    "turquia": "TR",
    "ucrania": "UA",
    "uruguay": "UY",
    "venezuela": "VE",
    "vietnam": "VN",
    "uk": "GB",
    "usa": "US",
    "u.s.a.": "US",
}

SPANISH_NAMES = {
    "AR": "Argentina",
    "AU": "Australia",
    "AT": "Austria",
    "BE": "Bélgica",
    "BO": "Bolivia",
    "BR": "Brasil",
    "CA": "Canadá",
    "CH": "Suiza",
    "CL": "Chile",
    "CN": "China",
    "CO": "Colombia",
    "CR": "Costa Rica",
    "CU": "Cuba",
    "CZ": "República Checa",
    "DE": "Alemania",
    "DK": "Dinamarca",
    "DO": "República Dominicana",
    "EC": "Ecuador",
    "EG": "Egipto",
    "ES": "España",
    "FI": "Finlandia",
    "FR": "Francia",
    "GB": "Reino Unido",
    "GR": "Grecia",
    "GT": "Guatemala",
    "HN": "Honduras",
    "HU": "Hungría",
    "IE": "Irlanda",
    "IL": "Israel",
    "IN": "India",
    "IT": "Italia",
    "JP": "Japón",
    "KR": "Corea del Sur",
    "MA": "Marruecos",
    "MX": "México",
    "NI": "Nicaragua",
    "NL": "Países Bajos",
    "NO": "Noruega",
    "NZ": "Nueva Zelanda",
    "PA": "Panamá",
    "PE": "Perú",
    "PH": "Filipinas",
    "PL": "Polonia",
    "PT": "Portugal",
    "PY": "Paraguay",
    "RU": "Rusia",
    "SA": "Arabia Saudita",
    "SE": "Suecia",
    "TR": "Turquía",
    "UA": "Ucrania",
    "US": "Estados Unidos",
    "UY": "Uruguay",
    "VE": "Venezuela",
    "VN": "Vietnam",
    "ZA": "Sudáfrica",
}


def _clean(value: str) -> str:
    return SPACES_RE.sub(" ", HTML_TAG_RE.sub(" ", str(value or ""))).strip()


def _country(code: str) -> dict[str, str] | None:
    try:
        record = pycountry.countries.get(alpha_2=code.upper())
    except (AttributeError, KeyError):
        return None
    if record is None:
        return None
    return {
        "country_code": record.alpha_2,
        "country": record.name,
        "country_es": SPANISH_NAMES.get(record.alpha_2, record.name),
    }


def country_from_code(value: str) -> dict[str, str] | None:
    """Resuelve un código ISO alpha-2/alpha-3 explícito."""
    raw = _clean(value).upper()
    if not raw or len(raw) > 3:
        return None
    if raw in {"UK", "U.K."}:
        raw = "GB"
    direct = _country(raw)
    if direct:
        return direct
    try:
        record = pycountry.countries.get(alpha_3=raw)
    except (AttributeError, KeyError):
        record = None
    return _country(record.alpha_2) if record is not None else None


def country_from_text(value: str) -> dict[str, str] | None:
    """Busca un país explícito dentro de una ubicación libre.

    Ejemplos: ``Moscow, Russia``, ``Buenos Aires, Argentina`` o ``RU``.
    No intenta adivinar por terminaciones, idioma ni IP.
    """
    text = _clean(value)
    if not text:
        return None
    lowered = text.casefold()
    direct = country_from_code(text)
    if direct:
        return direct
    try:
        record = pycountry.countries.lookup(text)
        if record is not None:
            return _country(record.alpha_2)
    except (LookupError, AttributeError, KeyError):
        pass

    for part in re.split(r"[,|;/]+", text):
        part = part.strip()
        if part:
            try:
                record = pycountry.countries.lookup(part)
                if record is not None:
                    return _country(record.alpha_2)
            except (LookupError, AttributeError, KeyError):
                pass
            alias = SPANISH_ALIASES.get(part.casefold())
            if alias:
                return _country(alias)

    # Coincidencia por nombre dentro de "ciudad, país" o "país, ciudad".
    candidates: list[tuple[int, str]] = []
    for alias, code in SPANISH_ALIASES.items():
        if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", lowered):
            candidates.append((len(alias), code))
    for record in pycountry.countries:
        name = str(getattr(record, "name", ""))
        if name and re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", lowered):
            candidates.append((len(name), record.alpha_2))
    if not candidates:
        return None
    # Preferir la coincidencia más específica (evita que "Guinea" gane a
    # "Guinea Ecuatorial").
    _, code = max(candidates, key=lambda item: item[0])
    return _country(code)


def country_from_profile(profile: dict) -> dict[str, str] | None:
    if not isinstance(profile, dict):
        return None
    for key in ("country_code", "country", "location", "country_name"):
        value = profile.get(key)
        if not value:
            continue
        if key == "country_code":
            country = country_from_code(str(value))
        else:
            country = country_from_text(str(value))
        if country:
            return country
    return None
