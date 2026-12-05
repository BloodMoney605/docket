"""Identidad del producto.

Todo lo visible (nombre, slug de directorios y User-Agent) se toma de aquí
para poder cambiarlo en un único lugar.
"""

from __future__ import annotations

APP_NAME = "Docket"
APP_SLUG = "docket"
APP_VERSION = "2.0.0"
APP_TAGLINE = "Local-first OSINT."
USER_AGENT = f"{APP_SLUG}/{APP_VERSION} (+local OSINT dashboard)"
