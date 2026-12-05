"""Ayudas compartidas por las pruebas unitarias."""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings


def make_settings(tmp_path: Path, **overrides) -> Settings:
    values = {
        "data_dir": tmp_path,
        "db_path": tmp_path / "test.db",
        "max_workers": 2,
        "module_timeout": 1.0,
        "http_timeout": 2.0,
        "max_response_bytes": 2048,
        "max_redirects": 3,
        "retries": 0,
        "rate_limit_per_second": 100.0,
        "log_level": "CRITICAL",
    }
    values.update(overrides)
    return Settings(**values)
