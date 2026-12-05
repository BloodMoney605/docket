"""Exportación CSV plana de una investigación."""

from __future__ import annotations

import csv
import io
from typing import Any


def _walk(rows: list[list[str]], module: str, status: str, path: str, value: Any) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _walk(rows, module, status, f"{path}.{key}" if path else str(key), child)
        return
    if isinstance(value, list):
        if not value:
            rows.append([module, status, path, "[]"])
            return
        for index, child in enumerate(value):
            _walk(rows, module, status, f"{path}[{index}]", child)
        return
    rows.append([module, status, path, "" if value is None else str(value)])


def export_csv(data: dict) -> str:
    rows: list[list[str]] = [["module", "status", "path", "value"]]
    for module in data.get("modules", []) or []:
        name = str(module.get("module") or "")
        status = str(module.get("status") or "")
        _walk(rows, name, status, "", module.get("data") or {})
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(rows)
    return buffer.getvalue()


def csv_filename(data: dict) -> str:
    target = str(data.get("target") or "investigacion")
    safe = "".join(char if char.isalnum() or char in "-_." else "_" for char in target)[:60]
    return f"docket-{safe or 'investigacion'}-{data.get('id', '')}.csv"
