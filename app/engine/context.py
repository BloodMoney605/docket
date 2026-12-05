"""Contexto que recibe cada módulo durante una ejecución."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

from ..core.config import Settings
from ..core.errors import CancelledError, ModuleTimeoutError
from ..security.net import SafeHTTPClient
from ..security.targets import Target


@dataclass
class ModuleContext:
    target: Target
    options: dict = field(default_factory=dict)
    settings: Settings | None = None
    client: SafeHTTPClient | None = None
    logger: logging.Logger = field(default_factory=lambda: logging.getLogger("module"))
    cancel: threading.Event = field(default_factory=threading.Event)
    deadline: float = field(default_factory=lambda: time.monotonic() + 45.0)

    def check_cancelled(self) -> None:
        if self.cancel.is_set():
            raise CancelledError("La investigación fue cancelada.")

    def remaining(self) -> float:
        return max(0.0, self.deadline - time.monotonic())

    def request_timeout(self, default: float | None = None) -> float:
        self.check_cancelled()
        remaining = self.remaining()
        if remaining <= 0.1:
            raise ModuleTimeoutError("No queda tiempo para completar la petición.")
        base = default if default is not None else (self.settings.http_timeout if self.settings else 15.0)
        return max(0.5, min(base, remaining))
