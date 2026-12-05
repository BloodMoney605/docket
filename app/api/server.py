"""Servidor HTTP local, API JSON y SSE."""

from __future__ import annotations

import hmac
import html
import ipaddress
import json
import logging
import mimetypes
import queue
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .. import APP_NAME, APP_VERSION
from ..core import config
from ..core.diagnostics import diagnostics_text
from ..core.diff import diff_json
from ..core.errors import AppError, ConfigError, PayloadTooLarge, ValidationError
from ..core.graph_export import graphml as export_graphml
from ..core.graph_export import neo4j as export_neo4j
from ..core.paths import UPLOAD_DIR_NAME, ensure_directory, is_within, resource_root
from ..core.tray import start_tray
from ..database.repository import Repository
from ..engine.engine import InvestigationEngine
from ..engine.planner import plan_for
from ..engine.registry import DEFAULT_REGISTRY
from ..exporters import (
    csv_filename,
    export_csv,
    export_json,
    export_markdown,
    filename,
    markdown_filename,
)
from ..security.targets import TargetType, detect_target

WEB_ROOT = (resource_root() / "frontend").resolve()
MAX_BODY = 1_500_000
MAX_UPLOAD_BODY = 200_000_000
UPLOAD_CHUNK = 64 * 1024
UPLOAD_SUFFIXES = {
    "file": set(),
    "pcap": {".pcap", ".pcapng"},
}
LOG = logging.getLogger("api")
UPDATE_CACHE: dict = {"at": 0.0, "payload": None}

CSP = (
    "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
    "object-src 'none'; form-action 'self'; "
    "img-src 'self' data: https://thumb.wikimedia.org https://upload.wikimedia.org "
    "https://*.gravatar.com https://*.cdninstagram.com https://*.fbcdn.net "
    "https://mc-heads.net https://avatars.githubusercontent.com "
    "https://*.githubusercontent.com https://*.rbxcdn.com "
    "https://*.steamstatic.com https://steamcommunity-a.akamaihd.net "
    "https://*.codeforces.org https://*.codeberg.org https://*.mastodon.social "
    "https://*.vimeocdn.com https://res.cloudinary.com; "
    "style-src 'self'; script-src 'self'; "
    "connect-src 'self' https://commons.wikimedia.org"
)


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, *, settings, engine, repository):
        super().__init__(address, handler)
        self.settings = settings
        self.engine = engine
        self.repository = repository

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: AppServer
    server_version = f"{APP_NAME}/{APP_VERSION}"
    protocol_version = "HTTP/1.1"
    timeout = 30

    # responses
    def _base_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")

    def _send_bytes(self, status, body: bytes, content_type: str, *, cache="no-store", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if self.close_connection:
            self.send_header("Connection", "close")
        self._base_headers()
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if getattr(self, "_head_only", False):
            return
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, status, payload, *, extra=None):
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self._send_bytes(
            status,
            body,
            "application/json; charset=utf-8",
            extra=extra,
        )

    def _error(self, status, code, message, details=None, *, extra=None):
        if self.command in ("POST", "PUT", "PATCH", "DELETE") and not getattr(self, "_body_read", False):
            self.close_connection = True
        error = {"code": code, "message": message}
        if details:
            error["details"] = details
        self._json(status, {"ok": False, "error": error}, extra=extra)

    # auth
    def _authorized(self) -> bool:
        settings = self.server.settings
        if not settings.auth_required:
            return True
        header = self.headers.get("Authorization", "")
        expected = f"Bearer {settings.api_token}"
        return hmac.compare_digest(header, expected)

    def _check_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = self.headers.get("Host", "")
        parsed = urllib.parse.urlsplit(origin)
        return bool(parsed.netloc) and parsed.netloc == host

    def _host_allowed(self) -> bool:
        """Evita DNS rebinding cuando el servidor escucha en loopback."""
        settings = self.server.settings
        if settings.allow_remote and not (settings.container_mode and not settings.auth_required):
            return True
        raw = self.headers.get("Host", "").strip().lower()
        if not raw:
            return False
        if raw.startswith("["):
            host = raw[1 : raw.find("]")] if "]" in raw else raw
        elif raw.count(":") == 1:
            host = raw.rsplit(":", 1)[0]
        else:
            host = raw
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return host.rstrip(".") == "localhost"

    # body
    def _read_json(self) -> dict:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValidationError("Content-Length inválido.") from exc
        if length > MAX_BODY:
            self.close_connection = True
            raise PayloadTooLarge("El cuerpo de la petición es demasiado grande.")
        if length <= 0:
            self._body_read = True
            return {}
        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            self.close_connection = True
            raise ValidationError("Se requiere Content-Type application/json.")
        raw = self.rfile.read(length)
        self._body_read = True
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValidationError(f"JSON inválido: {exc}") from exc
        if not isinstance(data, dict):
            raise ValidationError("Se esperaba un objeto JSON.")
        return data

    def _drain_body(self) -> None:
        if getattr(self, "_body_read", False):
            return
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            self.close_connection = True
            return
        if length > 0:
            self.rfile.read(length)
        self._body_read = True

    # HTTP
    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_OPTIONS(self):
        self._head_only = False
        self._method_not_allowed()

    def do_HEAD(self):
        self._head_only = True
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        if path.startswith("/api/"):
            self._method_not_allowed()
            return
        self._serve_static(path)

    def do_PUT(self):
        self._head_only = False
        self._method_not_allowed()

    def do_PATCH(self):
        self._head_only = False
        self._method_not_allowed()

    def _method_not_allowed(self):
        self._error(
            405,
            "method_not_allowed",
            "Método no permitido.",
            extra={"Allow": "GET, POST, DELETE"},
        )

    def _dispatch(self, method: str):
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        self._body_read = False
        self._head_only = False
        try:
            if method == "DELETE":
                self._drain_body()
            if not self._host_allowed():
                self._error(403, "bad_host", "Host no permitido.")
                return
            if path.startswith("/api/"):
                if not self._authorized():
                    self._error(401, "unauthorized", "Se requiere token de API.")
                    return
                if method in ("POST", "DELETE") and not self._check_origin():
                    self._error(403, "bad_origin", "Origen no permitido.")
                    return
                self._route_api(method, path, urllib.parse.parse_qs(parsed.query))
            else:
                if method != "GET":
                    self._error(405, "method_not_allowed", "Método no permitido.")
                    return
                self._serve_static(path)
        except PayloadTooLarge as exc:
            self._error(exc.http_status, exc.code, exc.message)
        except AppError as exc:
            self._error(exc.http_status, exc.code, exc.message, exc.details or None)
        except Exception:  # noqa: BLE001
            LOG.exception("Error no controlado en %s %s", method, path)
            self._error(500, "internal_error", "Error interno del servidor.")

    # API
    def _route_api(self, method: str, path: str, query: dict):
        if method == "GET" and path == "/api/health":
            self._health()
            return
        if method == "GET" and path == "/api/config":
            self._json(200, {"ok": True, "config": self.server.settings.public_dict()})
            return
        if method == "GET" and path == "/api/modules":
            self._modules()
            return
        if method == "GET" and path == "/api/diagnostics":
            self._diagnostics()
            return
        if method == "GET" and path == "/api/update":
            self._update()
            return
        if method == "POST" and path == "/api/shutdown":
            self._shutdown()
            return
        if method == "POST" and path == "/api/detect":
            self._detect()
            return
        if method == "POST" and path == "/api/forensics/upload":
            self._upload_forensic_file(query)
            return
        if path in ("/api/investigations", "/api/history"):
            if method == "GET":
                self._list_investigations(query)
                return
            if method == "POST":
                self._create_investigation()
                return
            if method == "DELETE" and path == "/api/investigations":
                self._json(200, {"ok": True, "deleted": self.server.repository.delete_all()})
                return

        parts = [part for part in path.split("/") if part]
        if len(parts) >= 3 and parts[:2] == ["api", "investigations"]:
            try:
                investigation_id = int(parts[2])
            except ValueError:
                self._error(400, "invalid_id", "ID inválido.")
                return
            if len(parts) == 3:
                if method == "GET":
                    self._get_investigation(investigation_id)
                    return
                if method == "DELETE":
                    deleted = self.server.repository.delete_investigation(investigation_id)
                    if not deleted:
                        self._error(404, "not_found", "Investigación no encontrada.")
                    else:
                        self._json(200, {"ok": True})
                    return
            if len(parts) == 4 and parts[3] == "cancel" and method == "POST":
                self._cancel(investigation_id)
                return
            if len(parts) == 4 and parts[3] == "events" and method == "GET":
                self._events(investigation_id)
                return
            if len(parts) == 4 and parts[3] == "export" and method == "GET":
                self._export(investigation_id, query)
                return
            if len(parts) == 4 and parts[3] == "graph" and method == "GET":
                self._graph_export(investigation_id, query)
                return
            if len(parts) == 4 and parts[3] == "print" and method == "GET":
                self._print_view(investigation_id)
                return
            if len(parts) == 4 and parts[3] == "compare" and method == "GET":
                self._compare(investigation_id)
                return

        self._error(404, "not_found", "Ruta de API desconocida.")

    def _health(self):
        try:
            count = self.server.repository.count()
        except Exception:  # noqa: BLE001
            count = None
        try:
            self.server.engine.hub.prune()
        except Exception:  # noqa: BLE001
            LOG.debug("No se pudo podar el bus de eventos", exc_info=True)
        self._json(
            200,
            {
                "ok": True,
                "app": APP_NAME,
                "version": APP_VERSION,
                "status": "ok",
                "modules": len(self.server.engine.registry),
                "active_investigations": self.server.engine.active_count(),
                "history_count": count,
                "github_configured": bool(self.server.settings.github_token),
                "auth_required": self.server.settings.auth_required,
            },
        )

    def _diagnostics(self):
        try:
            text = diagnostics_text(
                self.server.settings, self.server.engine, self.server.repository
            )
        except Exception as exc:  # noqa: BLE001
            text = f"No se pudo generar el diagnóstico: {exc}"
        self._json(
            200,
            {
                "ok": True,
                "version": APP_VERSION,
                "text": text,
            },
        )

    def _update(self):
        repo = str(getattr(self.server.settings, "update_repo", "") or "").strip()
        if not repo:
            self._json(
                200,
                {
                    "ok": True,
                    "current": APP_VERSION,
                    "update_available": False,
                    "disabled": True,
                },
            )
            return
        if repo.count("/") != 1 or not all(
            char.isalnum() or char in "._-" for char in repo.replace("/", "")
        ):
            self._json(
                200,
                {
                    "ok": False,
                    "current": APP_VERSION,
                    "update_available": False,
                    "error": "DOCKET_UPDATE_REPO debe tener el formato owner/repo.",
                },
            )
            return
        now = time.monotonic()
        cached = UPDATE_CACHE.get("payload")
        if cached is not None and now - float(UPDATE_CACHE.get("at", 0)) < 21_600:
            self._json(200, cached)
            return
        try:
            request = urllib.request.Request(
                f"https://api.github.com/repos/{repo}/releases/latest",
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"{APP_NAME}/{APP_VERSION}",
                },
            )
            with urllib.request.urlopen(request, timeout=3.5) as response:
                payload = json.loads(response.read(200_000).decode("utf-8", errors="replace"))
            latest = str(payload.get("tag_name") or "").strip().lstrip("v")

            def version(value: str) -> tuple[int, ...]:
                return tuple(int(part) for part in value.split(".") if part.isdigit())

            result = {
                "ok": True,
                "current": APP_VERSION,
                "latest": latest or APP_VERSION,
                "update_available": bool(latest) and version(latest) > version(APP_VERSION),
                "url": str(payload.get("html_url") or ""),
                "name": str(payload.get("name") or ""),
            }
            UPDATE_CACHE.update(at=now, payload=result)
            self._json(200, result)
        except Exception as exc:  # noqa: BLE001
            self._json(
                200,
                {
                    "ok": False,
                    "current": APP_VERSION,
                    "update_available": False,
                    "error": str(exc)[:200],
                },
            )

    def _shutdown(self):
        self._drain_body()
        self._json(200, {"ok": True, "message": "Docket se está deteniendo."})
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def _modules(self):
        specs = self.server.engine.registry.all_specs()
        self._json(
            200,
            {
                "ok": True,
                "modules": [
                    {
                        "name": spec.name,
                        "label": spec.label,
                        "description": spec.description,
                        "target_types": sorted(spec.target_types),
                        "timeout": spec.timeout,
                        "options": list(spec.options),
                        "available": spec.available,
                        "unstable": spec.unstable,
                        "unavailable_reason": spec.unavailable_reason,
                    }
                    for spec in specs
                ],
            },
        )

    def _detect(self):
        payload = self._read_json()
        target = detect_target(str(payload.get("target") or ""))
        plans = {}
        spec = self.server.engine.registry.get("dorks")
        can_dork = bool(spec and target.type.value in spec.target_types)
        for mode in ("fast", "full"):
            names = plan_for(target, mode, self.server.engine.registry)
            if can_dork and "dorks" not in names:
                names.append("dorks")
            plans[mode] = names
        self._json(
            200,
            {
                "ok": True,
                "target": {"value": target.value, "type": target.type.value},
                "plans": plans,
            },
        )

    def _upload_forensic_file(self, query: dict):
        """Recibe un archivo local temporal para File/PCAP Intelligence.

        El navegador no puede revelar una ruta local al servidor, así que el
        drop zone envía los bytes por loopback. El archivo se guarda con nombre
        saneado y UUID dentro de ``DOCKET_DATA_DIR/uploads``; nunca se ejecuta.
        """
        kind = (query.get("kind") or ["file"])[0].strip().lower()
        if kind not in UPLOAD_SUFFIXES:
            raise ValidationError("Tipo de carga inválido.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            self.close_connection = True
            raise ValidationError("Content-Length inválido.") from exc
        if length <= 0:
            raise ValidationError("El archivo está vacío.")
        if length > MAX_UPLOAD_BODY:
            self.close_connection = True
            raise PayloadTooLarge("El archivo supera el límite de 200 MB.")
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type not in ("application/octet-stream", "application/vnd.tcpdump.pcap"):
            self.close_connection = True
            raise ValidationError("Se requiere Content-Type application/octet-stream.")

        raw_name = urllib.parse.unquote(self.headers.get("X-Docket-Filename", ""))
        raw_name = raw_name.replace("\\", "/")
        name = Path(raw_name).name
        name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
        if not name:
            name = "upload.bin"
        if len(name) > 120:
            suffix = Path(name).suffix[-20:]
            name = name[: max(1, 120 - len(suffix))] + suffix
        suffix = Path(name).suffix.lower()
        allowed = UPLOAD_SUFFIXES[kind]
        if allowed and suffix not in allowed:
            raise ValidationError(
                "Para PCAP se requiere un archivo .pcap o .pcapng.",
            )

        directory = ensure_directory(self.server.settings.data_dir / UPLOAD_DIR_NAME)
        target = directory / f"{uuid.uuid4().hex}-{name}"
        written = 0
        try:
            self.connection.settimeout(300)
            with target.open("wb") as handle:
                while written < length:
                    chunk = self.rfile.read(min(UPLOAD_CHUNK, length - written))
                    if not chunk:
                        break
                    handle.write(chunk)
                    written += len(chunk)
            try:
                target.chmod(0o600)
            except OSError:
                pass
        except OSError as exc:
            target.unlink(missing_ok=True)
            self.close_connection = True
            raise ValidationError(f"No se pudo guardar el archivo: {exc}") from exc
        finally:
            self._body_read = True
        if written != length:
            target.unlink(missing_ok=True)
            self.close_connection = True
            raise ValidationError("La carga quedó incompleta.")
        self._json(
            201,
            {
                "ok": True,
                "name": name,
                "path": str(target),
                "size": written,
                "kind": kind,
            },
        )

    def _create_investigation(self):
        payload = self._read_json()
        target = str(payload.get("target") or "").strip()
        if not target:
            raise ValidationError("Falta el objetivo.")
        mode = str(payload.get("mode") or "fast")
        modules = payload.get("modules")
        if modules is not None and not isinstance(modules, list):
            raise ValidationError("modules debe ser una lista.")
        options = payload.get("options")
        if options is not None and not isinstance(options, dict):
            raise ValidationError("options debe ser un objeto.")
        target_type = payload.get("target_type")
        if target_type is not None:
            allowed = {item.value for item in TargetType}
            if str(target_type) not in allowed:
                raise ValidationError("target_type inválido.")
        include_dorks = payload.get("include_dorks", True)
        if not isinstance(include_dorks, bool):
            raise ValidationError("include_dorks debe ser booleano.")

        created = self.server.engine.start(
            target,
            mode=mode,
            modules=[str(item) for item in modules] if modules else None,
            options=options or {},
            target_type=str(target_type) if target_type else None,
            include_dorks=include_dorks,
        )
        self._json(202, {"ok": True, **created})

    def _list_investigations(self, query: dict):
        def one(name, default=None):
            values = query.get(name)
            return values[0] if values else default

        try:
            limit = int(one("limit", "50"))
            offset = int(one("offset", "0"))
        except ValueError:
            raise ValidationError("limit y offset deben ser números.")
        date_from = one("date_from")
        date_to = one("date_to")
        if date_from and len(date_from) == 10:
            date_from += "T00:00:00+00:00"
        if date_to and len(date_to) == 10:
            date_to += "T23:59:59+00:00"
        result = self.server.repository.list_investigations(
            query=one("q"),
            target_type=one("type"),
            date_from=date_from,
            date_to=date_to,
            module=one("module"),
            limit=limit,
            offset=offset,
        )
        self._json(200, {"ok": True, **result})

    def _get_investigation(self, investigation_id: int):
        data = self.server.repository.get_investigation(investigation_id)
        if not data:
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        self._json(200, {"ok": True, "investigation": data})

    def _compare(self, investigation_id: int):
        current = self.server.repository.get_investigation(investigation_id)
        if not current:
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        previous_id = current.get("previous_id")
        if not previous_id:
            self._json(
                200,
                {
                    "ok": True,
                    "current_id": investigation_id,
                    "previous_id": None,
                    "changes": [],
                    "note": "No hay una investigación anterior del mismo objetivo.",
                },
            )
            return
        previous = self.server.repository.get_investigation(int(previous_id))
        if not previous:
            self._json(
                200,
                {
                    "ok": True,
                    "current_id": investigation_id,
                    "previous_id": None,
                    "changes": [],
                    "note": "La investigación anterior ya no está en el historial.",
                },
            )
            return
        previous_modules = {item["module"]: item for item in previous.get("modules", [])}
        changes: list[dict] = []
        for module in current.get("modules", []):
            name = module.get("module")
            old_module = previous_modules.get(name)
            if old_module is None:
                changes.append(
                    {
                        "path": name,
                        "kind": "added",
                        "old": None,
                        "new": "módulo nuevo",
                    }
                )
                continue
            if old_module.get("status") != module.get("status"):
                changes.append(
                    {
                        "path": f"{name} (estado)",
                        "kind": "changed",
                        "old": old_module.get("status"),
                        "new": module.get("status"),
                    }
                )
            for change in diff_json(old_module.get("data") or {}, module.get("data") or {}, name):
                changes.append(change)
        self._json(
            200,
            {
                "ok": True,
                "current_id": investigation_id,
                "previous_id": int(previous_id),
                "changes": changes[:200],
                "truncated": len(changes) > 200,
            },
        )

    def _print_view(self, investigation_id: int):
        data = self.server.repository.get_investigation(investigation_id)
        if not data:
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        modules = []
        for module in data.get("modules", []):
            payload = json.dumps(module.get("data") or {}, ensure_ascii=False, indent=2)
            warnings = "".join(
                f"<li>{html.escape(str(item))}</li>" for item in (module.get("warnings") or [])
            )
            modules.append(
                f"""<section class="module">
  <h2>{html.escape(str(module.get("module") or ""))}
    <span>{html.escape(str(module.get("status") or ""))}</span></h2>
  <p class="meta">{module.get("duration_ms", 0)} ms</p>
  {f'<ul class="warnings">{warnings}</ul>' if warnings else ''}
  <pre>{html.escape(payload)}</pre>
</section>"""
            )
        report = data.get("report") or {}
        summary = report.get("summary") or {}
        graph = data.get("graph") or {}
        timeline = data.get("timeline") or {}
        entity_rows = "".join(
            f"<tr><td>{html.escape(str(item.get('type') or ''))}</td>"
            f"<td><code>{html.escape(str(item.get('value') or ''))}</code></td>"
            f"<td>{html.escape(', '.join(str(x) for x in (item.get('modules') or [])))}</td></tr>"
            for item in (report.get("entities") or [])[:40]
        )
        correlation_rows = "".join(
            f"<tr><td>{html.escape(str(item.get('kind') or ''))}</td>"
            f"<td><code>{html.escape(str(item.get('value') or ''))}</code></td>"
            f"<td>{html.escape(', '.join(str(x) for x in (item.get('modules') or [])))}</td></tr>"
            for item in (graph.get("correlations") or [])[:30]
        )
        timeline_rows = "".join(
            f"<tr><td>{html.escape(str(item.get('at') or '')[:19])}</td>"
            f"<td>{html.escape(str(item.get('kind') or ''))}</td>"
            f"<td>{html.escape(str(item.get('title') or ''))}</td>"
            f"<td>{html.escape(str(item.get('module') or ''))}</td></tr>"
            for item in (timeline.get("events") or [])[:50]
        )
        intel_html = ""
        if report or graph or timeline:
            intel_html = f"""
<section class="module">
  <h2>Inteligencia correlacionada</h2>
  <p class="meta">{summary.get('graph_nodes', 0)} entidades · {summary.get('graph_edges', 0)} relaciones · {summary.get('correlations', 0)} correlaciones · {summary.get('timeline_events', 0)} eventos</p>
  {f'<h3>Entidades</h3><table><tr><th>Tipo</th><th>Valor</th><th>Módulos</th></tr>{entity_rows}</table>' if entity_rows else ''}
  {f'<h3>Correlaciones</h3><table><tr><th>Tipo</th><th>Valor</th><th>Módulos</th></tr>{correlation_rows}</table>' if correlation_rows else ''}
  {f'<h3>Timeline</h3><table><tr><th>Hora</th><th>Tipo</th><th>Evento</th><th>Módulo</th></tr>{timeline_rows}</table>' if timeline_rows else ''}
</section>"""
        doc = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Docket · {html.escape(str(data.get("target") or ""))}</title>
<style>
  body {{ font-family: "Segoe UI", system-ui, sans-serif; color: #17202b; margin: 28px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 15px; margin: 0 0 4px; }}
  h2 span {{ font-size: 10px; text-transform: uppercase; color: #666; margin-left: 6px; }}
  .meta {{ color: #68778a; font-size: 11px; margin: 0 0 8px; }}
  .module {{ border-top: 1px solid #d9e1ea; padding-top: 12px; margin-top: 14px; }}
  pre {{ background: #f4f7fa; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; font-size: 10px; white-space: pre-wrap; word-break: break-word; }}
  .warnings {{ color: #8a5a00; font-size: 11px; }}
  h3 {{ font-size: 12px; margin: 14px 0 6px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 10px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 4px 6px; text-align: left; vertical-align: top; }}
  .toolbar {{ display: flex; gap: 8px; margin-bottom: 18px; }}
  button, a {{ padding: 7px 10px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; color: #17202b; text-decoration: none; font-size: 12px; cursor: pointer; }}
  @media print {{ .toolbar {{ display: none; }} body {{ margin: 12mm; }} pre {{ font-size: 9px; }} }}
</style>
</head>
<body>
<div class="toolbar">
  <button onclick="window.print()">Imprimir / Guardar PDF</button>
  <a href="/api/investigations/{investigation_id}/export?format=csv">Descargar CSV</a>
  <a href="/">Volver a Docket</a>
</div>
<h1>Docket · {html.escape(str(data.get("target") or ""))}</h1>
<p class="meta">{html.escape(str(data.get("target_type") or ""))} · {html.escape(str(data.get("status") or ""))} · {html.escape(str(data.get("created_at") or ""))} · {data.get("duration_ms", 0)} ms</p>
{intel_html}
{''.join(modules)}
</body>
</html>"""
        self._send_bytes(200, doc.encode("utf-8"), "text/html; charset=utf-8")

    def _cancel(self, investigation_id: int):
        self._drain_body()
        if not self.server.repository.get_investigation(investigation_id):
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        cancelled = self.server.engine.cancel(investigation_id)
        self._json(
            200,
            {
                "ok": True,
                "cancelled": cancelled,
                "message": "Cancelación solicitada." if cancelled else "La investigación ya terminó.",
            },
        )

    def _export(self, investigation_id: int, query: dict):
        data = self.server.repository.get_investigation(investigation_id)
        if not data:
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        fmt = (query.get("format") or ["md"])[0].lower()
        if fmt == "json":
            body = json.dumps(export_json(data), ensure_ascii=False, indent=2).encode("utf-8")
            name = filename(data)
            content_type = "application/json; charset=utf-8"
        elif fmt in ("md", "markdown"):
            body = export_markdown(data).encode("utf-8")
            name = markdown_filename(data)
            content_type = "text/markdown; charset=utf-8"
        elif fmt == "csv":
            body = export_csv(data).encode("utf-8")
            name = csv_filename(data)
            content_type = "text/csv; charset=utf-8"
        else:
            raise ValidationError("Formato de exportación inválido. Usa json, md o csv.")
        self._send_bytes(
            200,
            body,
            content_type,
            extra={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    def _graph_export(self, investigation_id: int, query: dict):
        data = self.server.repository.get_investigation(investigation_id)
        if not data:
            self._error(404, "not_found", "Investigación no encontrada.")
            return
        graph = data.get("graph") or {}
        fmt = (query.get("format") or ["graphml"])[0].lower()
        if fmt in ("graphml", "xml"):
            body = export_graphml(graph).encode("utf-8")
            name = f"docket-graph-{investigation_id}.graphml"
            content_type = "application/graphml+xml; charset=utf-8"
        elif fmt in ("neo4j", "json"):
            body = json.dumps(export_neo4j(graph), ensure_ascii=False, indent=2).encode("utf-8")
            name = f"docket-graph-{investigation_id}.json"
            content_type = "application/json; charset=utf-8"
        else:
            raise ValidationError("Formato de grafo inválido. Usa graphml o neo4j.")
        self._send_bytes(
            200,
            body,
            content_type,
            extra={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    # SSE
    def _chunk(self, data: bytes):
        self.wfile.write(f"{len(data):X}\r\n".encode("ascii"))
        self.wfile.write(data)
        self.wfile.write(b"\r\n")
        self.wfile.flush()

    def _event(self, event) -> bytes:
        payload = json.dumps(event.to_dict(), ensure_ascii=False, default=str)
        return (
            f"id: {event.seq}\n"
            f"event: {event.type}\n"
            f"data: {payload}\n\n"
        ).encode("utf-8")

    def _events(self, investigation_id: int):
        data = self.server.repository.get_investigation(investigation_id)
        if not data:
            self._error(404, "not_found", "Investigación no encontrada.")
            return

        channel = self.server.engine.hub.channel(investigation_id)
        if data.get("status") in ("completed", "partial", "failed", "cancelled") and not channel.snapshot():
            # Caso de historial tras reinicio/poda: no hay backlog que reproducir.
            channel.close()
        backlog, subscriber = channel.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Transfer-Encoding", "chunked")
        self._base_headers()
        self.end_headers()

        last_id = 0
        header_id = self.headers.get("Last-Event-ID", "")
        if header_id.isdigit():
            last_id = int(header_id)

        try:
            for event in backlog:
                if event.seq > last_id:
                    self._chunk(self._event(event))
            while True:
                try:
                    event = subscriber.get(timeout=15)
                except queue.Empty:
                    if not channel.is_subscribed(subscriber):
                        break
                    self._chunk(b": ping\n\n")
                    continue
                if event is None:
                    self._chunk(b"event: end\ndata: {}\n\n")
                    break
                self._chunk(self._event(event))
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.engine.hub.channel(investigation_id).unsubscribe(subscriber)
            try:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            self.close_connection = True

    # static
    def _serve_static(self, path: str):
        if path in ("", "/"):
            path = "/index.html"
        candidate = (WEB_ROOT / path.lstrip("/")).resolve()
        if not is_within(candidate, WEB_ROOT):
            self._error(403, "forbidden", "Acceso denegado.")
            return
        if not candidate.is_file():
            self._error(404, "not_found", "Archivo no encontrado.")
            return

        content_type, _ = mimetypes.guess_type(str(candidate))
        if candidate.suffix == ".js":
            content_type = "text/javascript; charset=utf-8"
        elif candidate.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif candidate.suffix == ".html":
            content_type = "text/html; charset=utf-8"
        elif candidate.suffix == ".svg":
            content_type = "image/svg+xml"
        content_type = content_type or "application/octet-stream"

        try:
            body = candidate.read_bytes()
        except OSError:
            self._error(500, "read_error", "No se pudo leer el recurso.")
            return

        extra = {}
        if candidate.suffix == ".html":
            extra["Content-Security-Policy"] = CSP
        self._send_bytes(
            200,
            body,
            content_type,
            cache="no-cache",
            extra=extra,
        )

    def log_message(self, fmt, *args):
        message = fmt % args
        if "/static/" in message or "favicon" in message or "/api/health" in message:
            return
        # DEBUG: el logging de cada petición no debe inundar la cola ni la
        # consola. Los errores y eventos importantes se registran aparte.
        LOG.debug("%s %s", self.address_string(), message)

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            self.close_connection = True


def _prune_uploads(settings) -> None:
    """Elimina cargas forenses temporales antiguas (más de 24 h)."""
    directory = settings.data_dir / UPLOAD_DIR_NAME
    if not directory.is_dir():
        return
    cutoff = time.time() - 86_400
    for path in directory.iterdir():
        try:
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)
        except OSError:
            LOG.debug("No se pudo podar una carga temporal", exc_info=True)


def create_server(
    settings=None,
    *,
    engine: InvestigationEngine | None = None,
    repository: Repository | None = None,
    port: int | None = None,
) -> AppServer:
    settings = settings or config.get_settings()
    settings.ensure_directories()
    _prune_uploads(settings)
    repository = repository or Repository(settings.db_path)
    repository.initialize()
    import app.modules  # noqa: F401

    engine = engine or InvestigationEngine(DEFAULT_REGISTRY, repository, settings)
    actual_port = settings.port if port is None else int(port)
    return AppServer(
        (settings.host, actual_port),
        Handler,
        settings=settings,
        engine=engine,
        repository=repository,
    )


def _existing_Docket(settings) -> str:
    """Devuelve la URL de una instancia de Docket ya abierta, si existe."""
    host = settings.host
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    display_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    for offset in range(0, 11):
        port = settings.port + offset
        try:
            request = urllib.request.Request(
                f"http://{display_host}:{port}/api/health",
                headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"},
            )
            with urllib.request.urlopen(request, timeout=0.55) as response:
                payload = json.loads(response.read(4096).decode("utf-8", errors="replace"))
                if payload.get("app") == APP_NAME:
                    return f"http://{display_host}:{port}/"
        except Exception:  # noqa: BLE001
            continue
    return ""


def serve(settings=None, *, open_browser: bool | None = None) -> None:
    settings = settings or config.get_settings()
    if open_browser is None:
        open_browser = bool(settings.open_browser)

    existing = _existing_Docket(settings)
    if existing:
        print("")
        print(f"  {APP_NAME} ya está abierto en {existing}")
        print("  Se reutiliza esa instancia; no se inicia otra.")
        print("")
        if open_browser:
            webbrowser.open(existing)
        return

    httpd = None
    last_error = None
    for offset in range(0, 11):
        try:
            httpd = create_server(settings, port=settings.port + offset)
            break
        except OSError as exc:
            last_error = exc
            continue
    if httpd is None:
        raise ConfigError(f"No se pudo abrir ningún puerto: {last_error}")

    actual_port = int(httpd.server_address[1])
    display_host = settings.host
    if display_host in ("0.0.0.0", "::", ""):
        display_host = "127.0.0.1"
    if ":" in display_host and not display_host.startswith("["):
        display_host = f"[{display_host}]"
    url = f"http://{display_host}:{actual_port}/"

    print("")
    print(f"  {APP_NAME} {APP_VERSION}")
    print("  ------------------------------------------------")
    print(f"  Dashboard: {url}")
    print(f"  Datos:     {settings.data_dir}")
    print(f"  Módulos:   {len(httpd.engine.registry)}")
    if settings.auth_required:
        print("  Acceso remoto habilitado: se requiere token Bearer en /api/.")
    elif settings.container_mode:
        print("  Contenedor local: publicá el puerto solo en 127.0.0.1 del host.")
    else:
        print("  Escucha local (loopback).")
    print("  Ctrl+C para detener.")
    print("")

    if open_browser:
        threading.Timer(0.9, lambda: webbrowser.open(url)).start()

    try:
        start_tray(url, httpd.shutdown)
    except Exception:  # noqa: BLE001 - la bandeja es opcional
        pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando…")
    finally:
        httpd.engine.shutdown()
        httpd.server_close()
