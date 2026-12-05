"""Logging no bloqueante y con redacción de secretos.

Los handlers de consola pueden bloquearse si la ventana de Windows entra en
modo selección (QuickEdit) o si nadie consume una tubería. Un handler síncrono
en ese caso bloquea también los hilos que atienden peticiones HTTP. Aquí los
logs se encolan con un límite y un hilo dedicado los escribe; si el destino se
bloquea, se descartan registros en vez de congelar la aplicación.
"""

from __future__ import annotations

import atexit
import logging
import queue
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .branding import APP_NAME

_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_MAX_QUEUE = 2000
_handlers: set["AsyncLogHandler"] = set()
_handlers_lock = threading.Lock()


class RedactionFilter(logging.Filter):
    def __init__(self, secrets: list[str] | tuple[str, ...] = ()) -> None:
        super().__init__()
        self.secrets = [value for value in secrets if value and len(value) >= 4]

    def filter(self, record: logging.LogRecord) -> bool:
        if not self.secrets:
            return True
        message = record.getMessage()
        for secret in self.secrets:
            message = message.replace(secret, "[REDACTED]")
        record.msg = message
        record.args = ()
        return True


class AsyncLogHandler(logging.Handler):
    """Entrega los registros a un handler de destino sin bloquear al emisor."""

    def __init__(self, target: logging.Handler, max_queue: int = _MAX_QUEUE) -> None:
        super().__init__()
        self.target = target
        self._queue: queue.Queue[logging.LogRecord | None] = queue.Queue(maxsize=max_queue)
        self._stopping = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="docket-log-writer",
            daemon=True,
        )
        self._thread.start()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._queue.put_nowait(record)
        except queue.Full:
            # El destino está bloqueado o es más lento que la aplicación.
            # Es preferible perder una línea de log a congelar una petición.
            pass

    def _run(self) -> None:
        while True:
            try:
                record = self._queue.get(timeout=0.5)
            except queue.Empty:
                if self._stopping.is_set():
                    break
                continue
            if record is None:
                break
            try:
                self.target.handle(record)
            except Exception:  # noqa: BLE001 - un log nunca debe tumbar la app
                pass

    def flush(self) -> None:
        # No se bloquea al hilo que llama a flush (p. ej. logging.shutdown).
        return

    def close(self) -> None:
        self._stopping.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=1.0)
        try:
            self.target.close()
        except Exception:  # noqa: BLE001
            pass
        super().close()


def _build_target(log_file: Path | None) -> logging.Handler:
    formatter = logging.Formatter(_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    if log_file is not None:
        try:
            log_file = Path(log_file)
            log_file.parent.mkdir(parents=True, exist_ok=True)
            target: logging.Handler = RotatingFileHandler(
                log_file,
                maxBytes=1_000_000,
                backupCount=2,
                encoding="utf-8",
            )
            target.setFormatter(formatter)
            return target
        except OSError:
            # Si no se puede escribir el archivo, se usa la consola.
            pass
    target = logging.StreamHandler(sys.stderr)
    target.setFormatter(formatter)
    return target


def _close_all() -> None:
    with _handlers_lock:
        handlers = list(_handlers)
        _handlers.clear()
    for handler in handlers:
        try:
            handler.close()
        except Exception:  # noqa: BLE001
            pass


atexit.register(_close_all)


def configure_logging(
    level: str = "INFO",
    secrets: list[str] | tuple[str, ...] = (),
    log_file: str | Path | None = None,
) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, str(level).upper(), logging.INFO))

    wanted_file = str(Path(log_file).resolve()) if log_file else None
    handler = None
    for existing in list(root.handlers):
        if getattr(existing, "_docket_handler", False):
            if getattr(existing, "_docket_log_file", None) == wanted_file:
                handler = existing
            else:
                root.removeHandler(existing)
                with _handlers_lock:
                    _handlers.discard(existing)
                try:
                    existing.close()
                except Exception:  # noqa: BLE001
                    pass

    if handler is None:
        target = _build_target(Path(log_file) if log_file else None)
        handler = AsyncLogHandler(target)
        handler._docket_handler = True  # type: ignore[attr-defined]
        handler._docket_log_file = wanted_file  # type: ignore[attr-defined]
        root.addHandler(handler)
        with _handlers_lock:
            _handlers.add(handler)

    handler.filters.clear()
    handler.addFilter(RedactionFilter(secrets))
    logging.getLogger(APP_NAME).debug(
        "logging inicializado (%s)", "archivo" if wanted_file else "consola no bloqueante"
    )
