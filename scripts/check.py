#!/usr/bin/env python3
"""Revisión local: compilación, pruebas unitarias y scan de secretos/rutas."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
EXCLUDE_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "build",
    "dist",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
}
EXCLUDE_FILES = {Path("scripts/check.py")}
TEXT_SUFFIXES = {
    ".py", ".md", ".toml", ".txt", ".json", ".yaml", ".yml", ".html",
    ".css", ".js", ".example", ".ps1", ".sh", ".cfg", ".ini",
}
DB_SUFFIXES = (".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3")

SECRET_PATTERNS = [
    ("GitHub token", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("GitHub fine-grained token", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Slack token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("Private key", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----")),
    ("Windows user path", re.compile(r"C:\\Users\\[A-Za-z0-9._-]+")),
    ("Unix home path", re.compile(r"/home/[A-Za-z0-9._-]+/")),
]


def _run(label: str, args: list[str]) -> bool:
    print(f"== {label} ==")
    result = subprocess.run([sys.executable, *args], cwd=ROOT)
    if result.returncode != 0:
        print(f"FALLO: {label}")
        return False
    print(f"OK: {label}")
    return True


def _scan() -> bool:
    print("== Revisión de secretos y rutas ==")
    findings: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in relative.parts):
            continue
        if relative in EXCLUDE_FILES:
            continue
        if path.suffix.lower() in DB_SUFFIXES:
            findings.append(f"{relative}: base de datos generada")
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != ".env.example":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{relative}: posible {label}")

    if findings:
        for finding in findings:
            print(f"  - {finding}")
        print(f"FALLO: {len(findings)} hallazgo(s)")
        return False
    print("OK: sin secretos, rutas personales ni bases de datos versionadas")
    return True


def main() -> int:
    checks = [
        _run("Compilación", ["-m", "compileall", "-q", "app", "tests", "scripts", "launcher.py"]),
        _run(
            "Pruebas unitarias",
            ["-m", "unittest", "discover", "-s", "tests/unit", "-t", "."],
        ),
        _scan(),
    ]
    if all(checks):
        print("")
        print("Revisión completa: OK")
        return 0
    print("")
    print("Revisión completa: FALLÓ")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
