"""Configuración por variables de entorno, con valores seguros por defecto."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Mapping

from .branding import APP_NAME, APP_VERSION, USER_AGENT
from .errors import ConfigError
from .paths import (
    app_root,
    ensure_directory,
    is_within,
    project_root,
    resolve_data_dir,
    resolve_db_path,
)


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, raw = line.split("=", 1)
        key = key.strip()
        value = raw.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _as_int(source: Mapping[str, str], key: str, default: int, minimum: int, maximum: int) -> int:
    raw = source.get(key)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} debe ser un número entero.") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{key} debe estar entre {minimum} y {maximum}.")
    return value


def _as_float(source: Mapping[str, str], key: str, default: float, minimum: float, maximum: float) -> float:
    raw = source.get(key)
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} debe ser un número.") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{key} debe estar entre {minimum} y {maximum}.")
    return value


def _as_bool(source: Mapping[str, str], key: str, default: bool) -> bool:
    raw = source.get(key)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on", "si", "sí")


def is_loopback_host(host: str) -> bool:
    value = (host or "").strip().lower()
    if value in ("127.0.0.1", "::1", "localhost"):
        return True
    if value.startswith("127."):
        return True
    return False


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8765
    open_browser: bool = True
    data_dir: Path = field(default_factory=resolve_data_dir)
    db_path: Path | None = None
    max_workers: int = 6
    module_timeout: float = 45.0
    http_timeout: float = 15.0
    max_response_bytes: int = 1_500_000
    max_redirects: int = 5
    retries: int = 2
    rate_limit_per_second: float = 4.0
    log_level: str = "INFO"
    github_token: str = field(default="", repr=False)
    update_repo: str = ""
    allow_remote: bool = False
    api_token: str = field(default="", repr=False)
    container_mode: bool = False
    user_agent: str = USER_AGENT

    def __post_init__(self) -> None:
        object.__setattr__(self, "host", str(self.host).strip() or "127.0.0.1")
        object.__setattr__(self, "data_dir", resolve_data_dir(self.data_dir))
        if self.db_path is None:
            object.__setattr__(self, "db_path", self.data_dir / "docket.db")
        else:
            db = Path(self.db_path).expanduser()
            object.__setattr__(self, "db_path", db if db.is_absolute() else (self.data_dir / db))
        object.__setattr__(self, "log_level", str(self.log_level).upper())

        if not 1 <= self.port <= 65535:
            raise ConfigError("DOCKET_PORT debe estar entre 1 y 65535.")
        if not 1 <= self.max_workers <= 64:
            raise ConfigError("DOCKET_MAX_WORKERS debe estar entre 1 y 64.")
        if not 0 < self.module_timeout <= 600:
            raise ConfigError("DOCKET_MODULE_TIMEOUT debe estar entre 0 y 600 segundos.")
        if not 0 < self.http_timeout <= 120:
            raise ConfigError("DOCKET_HTTP_TIMEOUT debe estar entre 0 y 120 segundos.")
        if not 1024 <= self.max_response_bytes <= 20_000_000:
            raise ConfigError("DOCKET_MAX_RESPONSE_BYTES debe estar entre 1024 y 20000000.")
        if not 0 <= self.max_redirects <= 10:
            raise ConfigError("DOCKET_MAX_REDIRECTS debe estar entre 0 y 10.")
        if not 0 <= self.retries <= 5:
            raise ConfigError("DOCKET_RETRIES debe estar entre 0 y 5.")
        if not 0 < self.rate_limit_per_second <= 100:
            raise ConfigError("DOCKET_RATE_LIMIT_PER_SECOND debe estar entre 0 y 100.")

        if not is_loopback_host(self.host):
            if self.container_mode:
                # Un contenedor tiene su propia red aislada. El puerto debe
                # publicarse solo en loopback del host. Si se define un token,
                # la API lo exige igualmente.
                object.__setattr__(self, "allow_remote", True)
            elif not self.allow_remote:
                raise ConfigError(
                    "Por seguridad el servidor solo puede escuchar en loopback. "
                    "Define DOCKET_ALLOW_REMOTE=1 y DOCKET_API_TOKEN para habilitar acceso remoto, "
                    "o DOCKET_CONTAINER=1 si corre dentro de un contenedor local."
                )
            if not self.container_mode and len(self.api_token) < 24:
                raise ConfigError(
                    "DOCKET_ALLOW_REMOTE requiere DOCKET_API_TOKEN de al menos 24 caracteres."
                )
            if self.container_mode and self.api_token and len(self.api_token) < 24:
                raise ConfigError(
                    "DOCKET_API_TOKEN debe tener al menos 24 caracteres."
                )

    @property
    def auth_required(self) -> bool:
        return self.allow_remote and bool(self.api_token)

    def ensure_directories(self) -> None:
        ensure_directory(self.data_dir)
        assert self.db_path is not None
        ensure_directory(self.db_path.parent)

    def public_dict(self) -> dict:
        """Configuración apta para mostrar en la interfaz. Nunca incluye secretos."""
        return {
            "app_name": APP_NAME,
            "version": APP_VERSION,
            "host": self.host,
            "port": self.port,
            "open_browser": self.open_browser,
            "data_dir": str(self.data_dir),
            "db_path": str(self.db_path),
            "max_workers": self.max_workers,
            "module_timeout": self.module_timeout,
            "http_timeout": self.http_timeout,
            "max_response_bytes": self.max_response_bytes,
            "max_redirects": self.max_redirects,
            "retries": self.retries,
            "rate_limit_per_second": self.rate_limit_per_second,
            "log_level": self.log_level,
            "github_configured": bool(self.github_token),
            "allow_remote": self.allow_remote,
            "auth_required": self.auth_required,
            "container_mode": self.container_mode,
        }

    def redaction_values(self) -> list[str]:
        return [value for value in (self.github_token, self.api_token) if value and len(value) >= 4]

    @classmethod
    def load(
        cls,
        env: Mapping[str, str] | None = None,
        env_file: str | Path | None = None,
    ) -> "Settings":
        """Carga entorno + .env. Las variables reales siempre tienen prioridad."""
        source: dict[str, str] = dict(os.environ) if env is None else dict(env)

        if env_file is None:
            configured = source.get("DOCKET_ENV_FILE")
            env_file = Path(configured) if configured else app_root() / ".env"
        env_path = Path(env_file)
        if env_path.is_file():
            for key, value in _read_env_file(env_path).items():
                source.setdefault(key, value)

        data_dir = resolve_data_dir(source.get("DOCKET_DATA_DIR"))
        db_path = resolve_db_path(data_dir, source.get("DOCKET_DB_PATH"))

        return cls(
            host=source.get("DOCKET_HOST", "127.0.0.1"),
            port=_as_int(source, "DOCKET_PORT", 8765, 1, 65535),
            open_browser=_as_bool(source, "DOCKET_OPEN_BROWSER", True),
            data_dir=data_dir,
            db_path=db_path,
            max_workers=_as_int(source, "DOCKET_MAX_WORKERS", 6, 1, 64),
            module_timeout=_as_float(source, "DOCKET_MODULE_TIMEOUT", 45.0, 0.1, 600.0),
            http_timeout=_as_float(source, "DOCKET_HTTP_TIMEOUT", 15.0, 0.1, 120.0),
            max_response_bytes=_as_int(
                source, "DOCKET_MAX_RESPONSE_BYTES", 1_500_000, 1024, 20_000_000
            ),
            max_redirects=_as_int(source, "DOCKET_MAX_REDIRECTS", 5, 0, 10),
            retries=_as_int(source, "DOCKET_RETRIES", 2, 0, 5),
            rate_limit_per_second=_as_float(
                source, "DOCKET_RATE_LIMIT_PER_SECOND", 4.0, 0.1, 100.0
            ),
            log_level=source.get("DOCKET_LOG_LEVEL", "INFO").upper(),
            github_token=source.get("GITHUB_TOKEN", "") or source.get("DOCKET_GITHUB_TOKEN", ""),
            update_repo=source.get("DOCKET_UPDATE_REPO", "").strip(),
            allow_remote=_as_bool(source, "DOCKET_ALLOW_REMOTE", False),
            api_token=source.get("DOCKET_API_TOKEN", ""),
            container_mode=_as_bool(source, "DOCKET_CONTAINER", False),
            user_agent=source.get("DOCKET_USER_AGENT", USER_AGENT),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.load()


def reset_settings() -> None:
    get_settings.cache_clear()


def validate_data_dir_is_local(settings: Settings) -> None:
    """Evita que la base termine dentro de los recursos de la aplicación."""
    if is_within(settings.data_dir, project_root() / "app"):
        raise ConfigError("DOCKET_DATA_DIR no puede estar dentro del paquete de la aplicación.")
