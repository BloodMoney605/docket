"""Adaptador de bandeja del sistema multiplataforma.

La implementación Win32 se carga únicamente en Windows. En Linux/macOS esta
capa devuelve ``None`` y el dashboard sigue funcionando sin bandeja.
"""

from __future__ import annotations

import sys
import threading


def start_tray(url: str, stop: callable) -> threading.Thread | None:
    """Inicia la bandeja si hay soporte nativo; nunca rompe el arranque."""
    if sys.platform != "win32":
        return None
    try:
        from .tray_win import start_tray as _start_tray
    except (ImportError, OSError):
        return None
    return _start_tray(url, stop)
