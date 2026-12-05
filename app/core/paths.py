"""Rutas de datos multiplataforma, sin rutas personales fijas."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .branding import APP_SLUG
from .errors import ConfigError


def project_root() -> Path:
    """Raíz del repositorio, calculada desde este archivo."""
    return Path(__file__).resolve().parents[2]


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """Directorio del ejecutable (o del repositorio en modo fuente)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return project_root()


def resource_root() -> Path:
    """Raíz de recursos empaquetados (frontend, datos internos).

    En modo fuente o instalado con pip, el frontend vive dentro del paquete
    ``app`` para que el wheel sea autocontenido. En el ejecutable de PyInstaller
    los recursos se copian a ``_MEIPASS/frontend``.
    """
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parents[1]


def default_data_dir() -> Path:
    """Directorio de datos por sistema operativo, sobrescribible por entorno."""
    configured = os.environ.get("DOCKET_DATA_DIR")
    if configured:
        return Path(configured).expanduser()

    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
        return root / APP_SLUG
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_SLUG

    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    return root / APP_SLUG


def resolve_data_dir(value: str | Path | None = None) -> Path:
    raw = Path(value).expanduser() if value is not None else default_data_dir()
    if not raw.is_absolute():
        raw = (Path.cwd() / raw).resolve()
    return raw


def resolve_db_path(data_dir: Path, value: str | Path | None = None) -> Path:
    configured = value if value is not None else os.environ.get("DOCKET_DB_PATH")
    if configured:
        path = Path(configured).expanduser()
        return path.resolve() if not path.is_absolute() else path
    return data_dir / "docket.db"


def ensure_directory(path: Path) -> Path:
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ConfigError(f"No se pudo crear el directorio de datos: {exc}") from exc
    if not path.is_dir():
        raise ConfigError(f"La ruta de datos no es un directorio: {path}")
    return path


def ensure_parent(path: Path) -> Path:
    ensure_directory(path.parent)
    return path


def is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


UPLOAD_DIR_NAME = "uploads"


def upload_dir(data_dir: Path) -> Path:
    return Path(data_dir) / UPLOAD_DIR_NAME


def remove_uploaded_file(data_dir: Path, path: str | Path) -> bool:
    """Borra únicamente copias temporales creadas por el endpoint forense."""
    candidate = Path(path).resolve()
    if not is_within(candidate, upload_dir(data_dir)):
        return False
    try:
        candidate.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False
