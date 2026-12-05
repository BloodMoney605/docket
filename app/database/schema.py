"""Esquema SQLite y migraciones."""

from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS investigations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target TEXT NOT NULL,
    target_type TEXT NOT NULL,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    duration_ms INTEGER,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    error TEXT
);

CREATE TABLE IF NOT EXISTS module_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    investigation_id INTEGER NOT NULL,
    module TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    duration_ms INTEGER,
    sources_json TEXT NOT NULL DEFAULT '[]',
    data_json TEXT NOT NULL DEFAULT '{}',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    errors_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE (investigation_id, module),
    FOREIGN KEY (investigation_id) REFERENCES investigations (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_investigations_created
    ON investigations (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_investigations_target
    ON investigations (target);
CREATE INDEX IF NOT EXISTS idx_investigations_type
    ON investigations (target_type);
CREATE INDEX IF NOT EXISTS idx_module_results_investigation
    ON module_results (investigation_id);
CREATE INDEX IF NOT EXISTS idx_module_results_module
    ON module_results (module);
"""


def initialize(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.executescript(SCHEMA_SQL)
    current = int(connection.execute("PRAGMA user_version").fetchone()[0])
    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"La base fue creada con una versión más nueva ({current}). "
            "Actualiza la aplicación."
        )
    connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
