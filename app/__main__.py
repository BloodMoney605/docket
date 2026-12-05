"""Punto de entrada de la aplicación."""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass

from app import APP_NAME, APP_VERSION  # noqa: E402
from app.api.server import serve  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.diagnostics import install_exception_hooks  # noqa: E402
from app.core.errors import ConfigError  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.core.paths import is_frozen  # noqa: E402
from app.database.repository import Repository  # noqa: E402
from app.engine.registry import DEFAULT_REGISTRY  # noqa: E402


def _tune_windows_console() -> None:
    """Evita que QuickEdit congele la salida del ejecutable empaquetado."""
    if sys.platform != "win32" or not is_frozen():
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # Quitar ENABLE_QUICK_EDIT_MODE y activar ENABLE_EXTENDED_FLAGS.
            kernel32.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)
    except Exception:  # noqa: BLE001 - consola ausente o API no disponible
        pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docket",
        description=f"{APP_NAME} · dashboard OSINT local",
    )
    parser.add_argument("--version", action="store_true", help="Muestra la versión.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Valida configuración, crea la base y muestra el estado de los módulos.",
    )
    parser.add_argument(
        "--list-modules", action="store_true", help="Lista los módulos registrados."
    )
    parser.add_argument("--host", default=None, help="Host de escucha (solo loopback por defecto).")
    parser.add_argument("--port", type=int, default=None, help="Puerto (por defecto 8765).")
    parser.add_argument("--no-browser", action="store_true", help="No abrir el navegador.")
    return parser


def _print_modules() -> None:
    specs = DEFAULT_REGISTRY.all_specs()
    if not specs:
        print("No hay módulos registrados.")
        return
    print(f"{'MÓDULO':<14} {'TIEMPO':>8}  TIPOS")
    for spec in specs:
        timeout = f"{spec.timeout:g}s" if spec.timeout else "global"
        print(f"{spec.name:<14} {timeout:>8}  {', '.join(sorted(spec.target_types))}")
        print(f"{'':<14} {spec.description}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0

    settings = get_settings()
    if args.host or args.port:
        try:
            settings = dataclasses.replace(
                settings,
                host=args.host or settings.host,
                port=args.port or settings.port,
            )
        except ConfigError as exc:
            print(f"Error de configuración: {exc}", file=sys.stderr)
            return 2

    _tune_windows_console()
    try:
        settings.ensure_directories()
        install_exception_hooks(settings)
    except (ConfigError, OSError) as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 2
    log_file = settings.data_dir / "docket.log" if is_frozen() else None
    configure_logging(
        settings.log_level,
        settings.redaction_values(),
        log_file=log_file,
    )
    import app.modules  # noqa: F401  (registra todos los módulos)

    if args.check:
        try:
            settings.ensure_directories()
            repository = Repository(settings.db_path)
            repository.initialize()
        except (ConfigError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        public = settings.public_dict()
        print(f"{public['app_name']} {public['version']}")
        print(f"Host:            {public['host']}:{public['port']}")
        print(f"Datos:           {public['data_dir']}")
        print(f"Base de datos:   {public['db_path']}")
        print(f"Concurrencia:    {public['max_workers']}")
        print(f"Timeout módulo:  {public['module_timeout']}s")
        print(f"Timeout HTTP:    {public['http_timeout']}s")
        print(f"GitHub token:    {'configurado' if public['github_configured'] else 'no configurado'}")
        print(f"Investigaciones: {repository.count()}")
        print("")
        _print_modules()
        return 0

    if args.list_modules:
        _print_modules()
        return 0

    try:
        serve(settings, open_browser=False if args.no_browser else None)
    except ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Error al iniciar el servidor: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
