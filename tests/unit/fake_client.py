"""Doble de red para pruebas de módulos, sin salir a internet."""

from __future__ import annotations

import atexit
import json
import tempfile
import time
from pathlib import Path

from app.core.config import Settings
from app.engine.context import ModuleContext
from app.security.targets import Target, build_target
from tests.unit.support import make_settings

_TMP = tempfile.TemporaryDirectory()
atexit.register(_TMP.cleanup)


class FakeResponse:
    def __init__(self, status=200, body=b"", headers=None, final_url="", redirects=None):
        self.status = status
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.body = body
        self.headers = {
            str(key).lower(): value if isinstance(value, list) else [str(value)]
            for key, value in (headers or {}).items()
        }
        self.final_url = final_url
        self.redirects = redirects or []
        self.truncated = False

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)

    def header(self, name: str, default: str = "") -> str:
        values = self.headers.get(name.lower())
        return ", ".join(values) if values else default


class FakeClient:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def fetch(self, url: str, **kwargs):
        self.calls.append(("fetch", url, kwargs))
        result = self.handler("fetch", url, kwargs)
        if isinstance(result, BaseException):
            raise result
        return result

    def get_json(self, url: str, **kwargs):
        self.calls.append(("get_json", url, kwargs))
        result = self.handler("get_json", url, kwargs)
        if isinstance(result, BaseException):
            raise result
        return result


def make_ctx(
    target: str | Target,
    handler,
    *,
    options: dict | None = None,
    settings: Settings | None = None,
    target_type: str | None = None,
) -> ModuleContext:
    settings = settings or make_settings(Path(_TMP.name))
    resolved = target if isinstance(target, Target) else build_target(target, target_type)
    return ModuleContext(
        target=resolved,
        options=dict(options or {}),
        settings=settings,
        client=FakeClient(handler),
        deadline=time.monotonic() + 15,
    )
