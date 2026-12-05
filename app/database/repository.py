"""Repositorio SQLite para investigaciones y resultados."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ..core.graph import build_graph
from ..core.report import build_report
from ..core.results import utc_now_iso
from ..core.timeline import build_timeline
from . import schema


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _json_load(value: str | None, fallback: Any):
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Repository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.db_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            schema.initialize(connection)

    # creation
    def create_investigation(
        self,
        target: str,
        target_type: str,
        mode: str,
        modules: list[str],
    ) -> int:
        created = utc_now_iso()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO investigations
                    (target, target_type, mode, status, created_at)
                VALUES (?, ?, ?, 'queued', ?)
                """,
                (target, target_type, mode, created),
            )
            investigation_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT INTO module_results (investigation_id, module, status)
                VALUES (?, ?, 'queued')
                """,
                [(investigation_id, name) for name in modules],
            )
            return investigation_id

    def add_module(self, investigation_id: int, module: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO module_results (investigation_id, module, status)
                VALUES (?, ?, 'queued')
                ON CONFLICT (investigation_id, module) DO NOTHING
                """,
                (investigation_id, module),
            )

    def start_investigation(self, investigation_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE investigations
                SET status = 'running', started_at = COALESCE(started_at, ?)
                WHERE id = ?
                """,
                (utc_now_iso(), investigation_id),
            )

    def mark_module_started(self, investigation_id: int, module: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE module_results
                SET status = 'running', started_at = COALESCE(started_at, ?)
                WHERE investigation_id = ? AND module = ?
                """,
                (utc_now_iso(), investigation_id, module),
            )

    # results
    def complete_module(
        self,
        investigation_id: int,
        module: str,
        payload: dict[str, Any],
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE module_results
                SET status = ?, started_at = ?, finished_at = ?, duration_ms = ?,
                    sources_json = ?, data_json = ?, warnings_json = ?, errors_json = ?
                WHERE investigation_id = ? AND module = ?
                """,
                (
                    str(payload.get("status", "error")),
                    payload.get("started_at"),
                    payload.get("finished_at"),
                    int(payload.get("duration_ms") or 0),
                    _json_dump(payload.get("sources") or []),
                    _json_dump(payload.get("data") or {}),
                    _json_dump(payload.get("warnings") or []),
                    _json_dump(payload.get("errors") or []),
                    investigation_id,
                    module,
                ),
            )

    def finish_investigation(
        self,
        investigation_id: int,
        status: str,
        *,
        duration_ms: int | None = None,
        error: str | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE investigations
                SET status = ?, finished_at = ?, duration_ms = ?, error = ?
                WHERE id = ?
                """,
                (status, utc_now_iso(), duration_ms, error, investigation_id),
            )

    def request_cancel(self, investigation_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE investigations SET cancel_requested = 1 WHERE id = ?",
                (investigation_id,),
            )

    # reads
    def get_investigation(self, investigation_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM investigations WHERE id = ?", (investigation_id,)
            ).fetchone()
            if row is None:
                return None
            modules = connection.execute(
                """
                SELECT * FROM module_results
                WHERE investigation_id = ?
                ORDER BY id ASC
                """,
                (investigation_id,),
            ).fetchall()
            data = self._investigation_dict(row, modules)
            previous = connection.execute(
                """
                SELECT id FROM investigations
                WHERE target = ? AND target_type = ? AND id < ?
                  AND status IN ('completed', 'partial')
                ORDER BY id DESC LIMIT 1
                """,
                (data.get("target"), data.get("target_type"), investigation_id),
            ).fetchone()
            data["previous_id"] = int(previous["id"]) if previous else None
            return data

    def list_investigations(
        self,
        *,
        query: str | None = None,
        target_type: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        module: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        clauses: list[str] = []
        params: list[Any] = []

        if query:
            clauses.append("i.target LIKE ? ESCAPE '\\'")
            params.append(f"%{_escape_like(query.strip())}%")
        if target_type:
            clauses.append("i.target_type = ?")
            params.append(target_type)
        if date_from:
            clauses.append("i.created_at >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("i.created_at <= ?")
            params.append(date_to)
        if module:
            clauses.append(
                "EXISTS (SELECT 1 FROM module_results mr "
                "WHERE mr.investigation_id = i.id AND mr.module = ?)"
            )
            params.append(module)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as connection:
            total = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM investigations i {where}", params
                ).fetchone()[0]
            )
            rows = connection.execute(
                f"""
                SELECT i.*,
                    (SELECT COUNT(*) FROM module_results mr
                     WHERE mr.investigation_id = i.id) AS module_count,
                    (SELECT GROUP_CONCAT(mr.module, ',') FROM module_results mr
                     WHERE mr.investigation_id = i.id) AS module_names
                FROM investigations i
                {where}
                ORDER BY i.id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        items = []
        for row in rows:
            item = dict(row)
            item["cancel_requested"] = bool(item.get("cancel_requested"))
            module_names = item.pop("module_names", "") or ""
            item["modules"] = [name for name in module_names.split(",") if name]
            items.append(item)
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def count(self) -> int:
        with self._connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM investigations").fetchone()[0])

    # deletes
    def delete_investigation(self, investigation_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM investigations WHERE id = ?", (investigation_id,)
            )
            return cursor.rowcount > 0

    def delete_all(self) -> int:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM investigations")
            return int(cursor.rowcount)

    # helpers
    @staticmethod
    def _investigation_dict(row: sqlite3.Row, modules: list[sqlite3.Row]) -> dict[str, Any]:
        data = dict(row)
        data["cancel_requested"] = bool(data.get("cancel_requested"))
        data["modules"] = [
            {
                "id": module["id"],
                "module": module["module"],
                "status": module["status"],
                "started_at": module["started_at"],
                "finished_at": module["finished_at"],
                "duration_ms": module["duration_ms"],
                "sources": _json_load(module["sources_json"], []),
                "data": _json_load(module["data_json"], {}),
                "warnings": _json_load(module["warnings_json"], []),
                "errors": _json_load(module["errors_json"], []),
            }
            for module in modules
        ]
        graph = build_graph(data)
        timeline = build_timeline(data, graph)
        data["graph"] = graph
        data["timeline"] = timeline
        data["report"] = build_report(data, graph, timeline)
        return data
