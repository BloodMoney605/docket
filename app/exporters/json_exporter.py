"""Exportador JSON."""

from __future__ import annotations

from ..core.branding import APP_NAME, APP_VERSION
from ..core.results import utc_now_iso


def export_json(investigation: dict) -> dict:
    return {
        "application": {"name": APP_NAME, "version": APP_VERSION},
        "exported_at": utc_now_iso(),
        "schema_version": 1,
        "investigation": investigation,
    }


def filename(investigation: dict, extension: str = "json") -> str:
    target = str(investigation.get("target") or "objetivo")
    safe = "".join(char if char.isalnum() or char in "._-" else "_" for char in target)[:60]
    return f"docket-{safe}-{investigation.get('id', 'nuevo')}.{extension}"
