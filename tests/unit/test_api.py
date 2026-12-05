"""Pruebas de la API HTTP y SSE con un servidor real en loopback."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

from app.api.server import create_server
from app.core.results import ModuleResult
from app.database.repository import Repository
from app.engine.engine import InvestigationEngine
from app.engine.registry import ModuleRegistry, ModuleSpec
from tests.unit.support import make_settings


def _ok(ctx):
    return ModuleResult.ok(
        module="ok",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={"value": 1},
    )


def _wait(ctx):
    for _ in range(500):
        ctx.check_cancelled()
        time.sleep(0.01)
    return ModuleResult.ok(
        module="wait", target=ctx.target.value, target_type=ctx.target.type.value
    )


def _registry() -> ModuleRegistry:
    registry = ModuleRegistry()
    registry.register(
        ModuleSpec(
            name="ok",
            label="OK",
            description="fake ok",
            target_types=frozenset({"domain"}),
            runner=_ok,
        )
    )
    registry.register(
        ModuleSpec(
            name="wait",
            label="Wait",
            description="fake wait",
            target_types=frozenset({"domain"}),
            runner=_wait,
            timeout=10,
        )
    )
    return registry


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.settings = make_settings(Path(cls.tmp.name), max_workers=2, module_timeout=5)
        cls.settings.ensure_directories()
        cls.repo = Repository(cls.settings.db_path)
        cls.repo.initialize()
        cls.engine = InvestigationEngine(_registry(), cls.repo, cls.settings)
        cls.server = create_server(
            cls.settings, engine=cls.engine, repository=cls.repo, port=0
        )
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.engine.shutdown()
        cls.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        request_headers = {"Accept": "application/json"}
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            request_headers["Content-Type"] = "application/json"
        request_headers.update(headers or {})
        connection.request(method, path, body=payload, headers=request_headers)
        response = connection.getresponse()
        raw = response.read()
        result = {
            "status": response.status,
            "headers": dict(response.getheaders()),
            "raw": raw,
        }
        try:
            result["json"] = json.loads(raw.decode())
        except (ValueError, UnicodeDecodeError):
            result["json"] = None
        connection.close()
        return result

    def upload(self, body, *, filename="sample.bin", kind="file"):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.request(
            "POST",
            f"/api/forensics/upload?kind={kind}",
            body=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/octet-stream",
                "X-Docket-Filename": filename,
            },
        )
        response = connection.getresponse()
        raw = response.read()
        connection.close()
        try:
            payload = json.loads(raw.decode())
        except (ValueError, UnicodeDecodeError):
            payload = None
        return {"status": response.status, "json": payload, "raw": raw}

    def wait_terminal(self, investigation_id):
        for _ in range(100):
            response = self.request("GET", f"/api/investigations/{investigation_id}")
            data = response["json"]["investigation"]
            if data["status"] in ("completed", "partial", "failed", "cancelled"):
                return data
            time.sleep(0.05)
        self.fail("La investigación no terminó")

    def test_health_config_modules(self):
        health = self.request("GET", "/api/health")["json"]
        self.assertTrue(health["ok"])
        self.assertEqual(health["modules"], 2)
        config = self.request("GET", "/api/config")["json"]["config"]
        self.assertNotIn("github_token", config)
        modules = self.request("GET", "/api/modules")["json"]["modules"]
        self.assertEqual({item["name"] for item in modules}, {"ok", "wait"})

    def test_detect(self):
        response = self.request("POST", "/api/detect", {"target": "example.com"})
        self.assertEqual(response["status"], 200)
        self.assertEqual(response["json"]["target"]["type"], "domain")

    def test_investigation_lifecycle_export_and_sse(self):
        response = self.request(
            "POST",
            "/api/investigations",
            {"target": "lifecycle.example", "modules": ["ok"]},
        )
        self.assertEqual(response["status"], 202)
        investigation_id = response["json"]["id"]
        data = self.wait_terminal(investigation_id)
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["modules"][0]["data"], {"value": 1})
        self.assertIn("graph", data)
        self.assertIn("timeline", data)
        self.assertIn("report", data)
        self.assertGreaterEqual(data["graph"]["stats"]["nodes"], 1)
        self.assertGreaterEqual(data["timeline"]["count"], 2)

        listing = self.request("GET", "/api/investigations?q=lifecycle&type=domain")["json"]
        self.assertEqual(listing["total"], 1)

        sse = self.request("GET", f"/api/investigations/{investigation_id}/events")
        text = sse["raw"].decode()
        self.assertIn("event: investigation.finished", text)
        self.assertIn("event: end", text)
        self.assertIn("module.finished", text)

        exported = self.request("GET", f"/api/investigations/{investigation_id}/export?format=json")
        self.assertEqual(exported["status"], 200)
        self.assertIn("attachment", exported["headers"].get("Content-Disposition", ""))
        self.assertEqual(exported["json"]["investigation"]["id"], investigation_id)

        markdown = self.request("GET", f"/api/investigations/{investigation_id}/export?format=md")
        self.assertIn(b"# Informe OSINT", markdown["raw"])

        graphml = self.request("GET", f"/api/investigations/{investigation_id}/graph?format=graphml")
        self.assertEqual(graphml["status"], 200)
        self.assertIn(b"<graphml", graphml["raw"])
        neo4j = self.request("GET", f"/api/investigations/{investigation_id}/graph?format=neo4j")
        self.assertEqual(neo4j["status"], 200)
        self.assertIn("nodes", neo4j["json"])

        deleted = self.request("DELETE", f"/api/investigations/{investigation_id}")
        self.assertEqual(deleted["status"], 200)
        missing = self.request("GET", f"/api/investigations/{investigation_id}")
        self.assertEqual(missing["status"], 404)

    def test_phone_target_detection(self):
        response = self.request("POST", "/api/detect", {"target": "+54 9 11 1234-5678"})
        self.assertEqual(response["json"]["target"]["type"], "phone")
        self.assertEqual(response["json"]["target"]["value"], "+5491112345678")

    def test_forensic_upload_creates_isolated_file(self):
        response = self.upload(b"demo forensic bytes", filename="..\\demo.txt")
        self.assertEqual(response["status"], 201)
        payload = response["json"]
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["name"], "demo.txt")
        uploaded = Path(payload["path"])
        self.assertTrue(uploaded.is_file())
        self.assertEqual(uploaded.read_bytes(), b"demo forensic bytes")
        self.assertIn("uploads", uploaded.parts)

        rejected = self.upload(b"not a pcap", filename="demo.txt", kind="pcap")
        self.assertEqual(rejected["status"], 400)
        self.assertIn("pcap", rejected["json"]["error"]["message"].lower())

    def test_forensic_upload_requires_octet_stream(self):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(
            "POST",
            "/api/forensics/upload?kind=file",
            body=b"x",
            headers={"Content-Type": "application/json", "X-Docket-Filename": "x.bin"},
        )
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 400)
        connection.close()

    def test_cancel(self):
        response = self.request(
            "POST",
            "/api/investigations",
            {"target": "example.com", "modules": ["wait"]},
        )
        investigation_id = response["json"]["id"]
        time.sleep(0.15)
        cancel = self.request("POST", f"/api/investigations/{investigation_id}/cancel")
        self.assertEqual(cancel["status"], 200)
        data = self.wait_terminal(investigation_id)
        self.assertEqual(data["status"], "cancelled")

    def test_static_and_traversal(self):
        index = self.request("GET", "/")
        self.assertEqual(index["status"], 200)
        self.assertIn(b"Docket", index["raw"])
        self.assertIn("Content-Security-Policy", index["headers"])
        blocked = self.request("GET", "/static/../../app/__init__.py")
        self.assertEqual(blocked["status"], 403)

    def test_host_header_rebinding_guard(self):
        for evil in ("evil.example", "127.0.0.1.evil.example"):
            connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
            connection.putrequest("GET", "/api/health", skip_host=True)
            connection.putheader("Host", evil)
            connection.endheaders()
            response = connection.getresponse()
            response.read()
            self.assertEqual(response.status, 403)
            connection.close()

        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest("GET", "/api/health", skip_host=True)
        connection.putheader("Host", "127.0.0.1")
        connection.endheaders()
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 200)
        connection.close()

    def test_origin_guard_on_post(self):
        blocked = self.request(
            "POST",
            "/api/detect",
            {"target": "example.com"},
            headers={"Origin": "http://evil.example"},
        )
        self.assertEqual(blocked["status"], 403)
        allowed = self.request(
            "POST",
            "/api/detect",
            {"target": "example.com"},
            headers={"Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(allowed["status"], 200)

    def test_missing_and_bad_json(self):
        self.assertEqual(self.request("GET", "/api/investigations/9999")["status"], 404)
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("POST", "/api/investigations", body=b"{}", headers={})
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 400)
        connection.close()

    def test_sse_for_finished_investigation_without_channel_ends(self):
        investigation_id = self.repo.create_investigation(
            "old.example", "domain", "fast", ["ok"]
        )
        self.repo.finish_investigation(investigation_id, "completed", duration_ms=1)
        response = self.request("GET", f"/api/investigations/{investigation_id}/events")
        text = response["raw"].decode()
        self.assertIn("event: end", text)
        self.assertEqual(response["status"], 200)

    def test_unsupported_methods_return_json_405(self):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("OPTIONS", "/api/health")
        response = connection.getresponse()
        body = response.read()
        self.assertEqual(response.status, 405)
        self.assertEqual(response.getheader("Allow"), "GET, POST, DELETE")
        self.assertIn(b"method_not_allowed", body)
        connection.close()

    def test_head_static_and_api(self):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("HEAD", "/")
        response = connection.getresponse()
        body = response.read()
        self.assertEqual(response.status, 200)
        self.assertEqual(body, b"")
        self.assertGreater(int(response.getheader("Content-Length", "0")), 0)
        connection.close()

        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("HEAD", "/api/health")
        response = connection.getresponse()
        body = response.read()
        self.assertEqual(response.status, 405)
        self.assertEqual(body, b"")
        connection.close()

    def test_body_limit(self):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest("POST", "/api/investigations")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", "2000000")
        connection.endheaders()
        response = connection.getresponse()
        body = response.read()
        self.assertEqual(response.status, 413)
        self.assertIn(b"payload_too_large", body)
        connection.close()


class ApiAuthTests(unittest.TestCase):
    def test_container_without_token_only_accepts_loopback_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = make_settings(
                Path(tmp),
                host="0.0.0.0",
                container_mode=True,
                allow_remote=True,
                api_token="",
            )
            settings.ensure_directories()
            repo = Repository(settings.db_path)
            repo.initialize()
            engine = InvestigationEngine(_registry(), repo, settings)
            server = create_server(settings, engine=engine, repository=repo, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            try:
                connection = HTTPConnection("127.0.0.1", port, timeout=5)
                connection.putrequest("GET", "/api/health", skip_host=True)
                connection.putheader("Host", "attacker.example")
                connection.endheaders()
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 403)
                connection.close()

                connection = HTTPConnection("127.0.0.1", port, timeout=5)
                connection.putrequest("GET", "/api/health", skip_host=True)
                connection.putheader("Host", "127.0.0.1")
                connection.endheaders()
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 200)
                connection.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
                engine.shutdown()

    def test_token_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = make_settings(Path(tmp), allow_remote=True, api_token="x" * 32)
            settings.ensure_directories()
            repo = Repository(settings.db_path)
            repo.initialize()
            engine = InvestigationEngine(_registry(), repo, settings)
            server = create_server(settings, engine=engine, repository=repo, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            try:
                connection = HTTPConnection("127.0.0.1", port, timeout=5)
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 401)
                connection.close()

                connection = HTTPConnection("127.0.0.1", port, timeout=5)
                connection.request(
                    "GET", "/api/health", headers={"Authorization": f"Bearer {'x' * 32}"}
                )
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 200)
                connection.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
                engine.shutdown()


if __name__ == "__main__":
    unittest.main()
