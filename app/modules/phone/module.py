"""Inteligencia de teléfono con metadatos públicos de libphonenumber.

No devuelve el titular, direcciones ni teléfonos privados. Solo valida el
número y describe país, región, carrier, zona horaria y tipo de línea.
"""

from __future__ import annotations

import phonenumbers
from phonenumbers import carrier, geocoder, timezone

from ...core.errors import ValidationError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module
from ...security.validators import normalize_phone

LINE_TYPES = {
    phonenumbers.PhoneNumberType.MOBILE: "móvil",
    phonenumbers.PhoneNumberType.FIXED_LINE: "fijo",
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "fijo o móvil",
    phonenumbers.PhoneNumberType.TOLL_FREE: "gratuito",
    phonenumbers.PhoneNumberType.PREMIUM_RATE: "tarifa premium",
    phonenumbers.PhoneNumberType.SHARED_COST: "coste compartido",
    phonenumbers.PhoneNumberType.VOIP: "VoIP",
    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "número personal",
    phonenumbers.PhoneNumberType.PAGER: "buscapersonas",
    phonenumbers.PhoneNumberType.UAN: "UAN",
    phonenumbers.PhoneNumberType.VOICEMAIL: "buzón de voz",
    phonenumbers.PhoneNumberType.UNKNOWN: "desconocido",
}


def _format(number: phonenumbers.PhoneNumber, fmt: int) -> str:
    try:
        return phonenumbers.format_number(number, fmt)
    except Exception:  # noqa: BLE001 - metadata parcial
        return ""


@register_module(
    name="phone",
    label="Phone Intelligence",
    description=(
        "Valida un teléfono y obtiene país, región, carrier, zona horaria y tipo "
        "de línea con libphonenumber. No busca titulares ni datos privados."
    ),
    target_types={"phone"},
    timeout=10,
)
def run(ctx: ModuleContext) -> ModuleResult:
    try:
        normalized = normalize_phone(ctx.target.value)
    except ValidationError as exc:
        return ModuleResult.failure(
            module="phone",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="invalid_phone",
            message=str(exc),
        )

    try:
        number = phonenumbers.parse(normalized, None)
    except phonenumbers.NumberParseException as exc:
        return ModuleResult.failure(
            module="phone",
            target=normalized,
            target_type=ctx.target.type.value,
            code="invalid_phone",
            message=str(exc),
        )

    region = phonenumbers.region_code_for_number(number) or ""
    carrier_name = carrier.name_for_number(number, "es") or carrier.name_for_number(number, "en") or ""
    location = geocoder.description_for_number(number, "es") or geocoder.description_for_number(number, "en") or ""
    zones = list(timezone.time_zones_for_number(number))
    line_type = LINE_TYPES.get(phonenumbers.number_type(number), "desconocido")
    national = _format(number, phonenumbers.PhoneNumberFormat.NATIONAL)
    international = _format(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    query = normalized.replace("+", "%2B")
    data = {
        "phone": normalized,
        "valid": phonenumbers.is_valid_number(number),
        "possible": phonenumbers.is_possible_number(number),
        "country_code": number.country_code,
        "region": region,
        "location": location,
        "carrier": carrier_name,
        "line_type": line_type,
        "timezone": zones,
        "national": national,
        "international": international,
        "e164": normalized,
        "search_urls": [
            {"name": "Google", "url": f"https://www.google.com/search?q=%22{query}%22"},
            {"name": "Bing", "url": f"https://www.bing.com/search?q=%22{query}%22"},
        ],
    }
    warnings = [
        "El módulo no identifica al titular ni consulta filtraciones.",
        "El carrier y la región dependen de la metadata pública de libphonenumber.",
    ]
    return ModuleResult.ok(
        module="phone",
        target=normalized,
        target_type=ctx.target.type.value,
        data=data,
        sources=[
            Source(
                name="Google libphonenumber",
                url="https://github.com/google/libphonenumber",
            ),
            Source(
                name="python-phonenumbers",
                url="https://github.com/daviddrysdale/python-phonenumbers",
            ),
        ],
        warnings=warnings,
    )
