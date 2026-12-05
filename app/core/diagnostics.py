"""Registro de fallos y diagnóstico local."""

from __future__ import annotations

import platform
import sys
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path

from .branding import APP_NAME, APP_VERSION
from .paths import ensure_directory


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _data_dir(settings) -> Path:
    path = settings.data_dir
    ensure_directory(path)
    return path


def write_crash(settings, exc_type, exc, tb) -> Path:
    """Escribe un fallo no controlado en `crash.log` y devuelve la ruta."""
    path = _data_dir(settings) / "crash.log"
    text = (
        f"\n[{_now()}] {APP_NAME} {APP_VERSION}\n"
        f"Python {platform.python_version()} · {platform.platform()}\n"
        f"Tipo: {exc_type.__name__ if exc_type else 'desconocido'}\n"
        f"Mensaje: {exc}\n"
        f"{''.join(traceback.format_exception(exc_type, exc, tb))}\n"
    )
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(text)
    except OSError:
        pass
    return path


def install_exception_hooks(settings) -> None:
    """Registra fallos del hilo principal y de hilos secundarios."""

    def _hook(exc_type, exc, tb):
        write_crash(settings, exc_type, exc, tb)
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook

    def _thread_hook(args):
        write_crash(settings, args.exc_type, args.exc_value, args.exc_traceback)
        threading.__excepthook__(args)

    threading.excepthook = _thread_hook


def _tail(path: Path, lines: int = 40) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(sin archivo)"
    return "\n".join(content[-lines:]) if content else "(vacío)"


def diagnostics_text(settings, engine, repository) -> str:
    """Resumen copiable para soporte, sin secretos."""
    data_dir = settings.data_dir
    try:
        count = repository.count()
    except Exception:  # noqa: BLE001
        count = "?"
    try:
        modules = len(engine.registry)
    except Exception:  # noqa: BLE001
        modules = "?"
    lines = [
        f"{APP_NAME} {APP_VERSION}",
        f"Python: {platform.python_version()}",
        f"Sistema: {platform.platform()}",
        f"Ejecutable congelado: {getattr(sys, 'frozen', False)}",
        f"Host: {settings.host}",
        f"Puerto: {settings.port}",
        f"Directorio de datos: {data_dir}",
        f"Base de datos: {settings.db_path}",
        f"Módulos: {modules}",
        f"Investigaciones: {count}",
        "",
        "--- docket.log (últimas líneas) ---",
        _tail(data_dir / "docket.log"),
        "",
        "--- crash.log (últimas líneas) ---",
        _tail(data_dir / "crash.log"),
    ]
    return "\n".join(lines)
