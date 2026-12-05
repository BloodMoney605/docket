"""Pruebas del módulo HTTP con un servidor local real."""

from __future__ import annotations

import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app.engine.context import ModuleContext
from app.modules.http.module import run
from app.security.net import SafeHTTPClient
from app.security.targets import build_target
from tests.unit.support import make_settings


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, status, body=b"", headers=None):
        self.send_response(status)
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            body = b"""<html><head><title>Test Site</title>
            <meta name="description" content="demo">
            <meta name="generator" content="WordPress"></head>
            <body><div class="wp-content"><form><input type="password"></form></div></body></html>"""
            self._send(
                200,
                body,
                {
                    "Content-Type": "text/html; charset=utf-8",
                    "Strict-Transport-Security": "max-age=31536000",
                    "Content-Security-Policy": "default-src 'self'",
                    "X-Frame-Options": "DENY",
                    "X-Content-Type-Options": "nosniff",
                    "Referrer-Policy": "strict-origin-when-cross-origin",
                    "Set-Cookie": "sid=1; Secure; HttpOnly; SameSite=Lax",
                },
            )
        elif path == "/robots.txt":
            self._send(
                200,
                b"User-agent: *\nDisallow: /admin\nSitemap: /sitemap.xml\n",
                {"Content-Type": "text/plain"},
            )
        elif path == "/sitemap.xml":
            self._send(200, b"<urlset></urlset>", {"Content-Type": "application/xml"})
        else:
            self._send(404, b"no", {"Content-Type": "text/plain"})


class HttpModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = make_settings(Path(self.tmp.name), rate_limit_per_second=100)

    def _context(self, url):
        return ModuleContext(
            target=build_target(url, "url"),
            settings=self.settings,
            client=SafeHTTPClient(self.settings, allow_private=True),
            deadline=time.monotonic() + 15,
        )

    def test_full_analysis(self):
        result = run(self._context(f"http://127.0.0.1:{self.port}/"))
        self.assertEqual(result.status, "ok")
        data = result.data
        self.assertEqual(data["status"], 200)
        self.assertEqual(data["title"], "Test Site")
        self.assertIn("WordPress", data["technologies"])
        self.assertEqual(data["security_score"], 90)
        self.assertEqual(len(data["security_checks"]), 6)
        self.assertEqual(data["forms"], 1)
        self.assertEqual(data["password_inputs"], 1)
        self.assertTrue(data["robots"]["found"])
        self.assertTrue(data["sitemap"]["found"])
        self.assertTrue(data["cookies"][0]["secure"])
        self.assertTrue(data["cookies"][0]["httponly"])
        self.assertEqual(data["cookies"][0]["samesite"], "lax")
        self.assertNotIn("set-cookie", data["headers"])
        self.assertTrue(any("HTTP sin cifrar" in warning for warning in data["warnings"]))

    def test_connection_failure(self):
        result = run(self._context("http://127.0.0.1:1/"))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "http_unavailable")

    def test_private_target_blocked(self):
        target = build_target(f"http://127.0.0.1:{self.port}/", "url")
        context = ModuleContext(
            target=target,
            settings=self.settings,
            client=SafeHTTPClient(self.settings),
            deadline=time.monotonic() + 10,
        )
        result = run(context)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "blocked_target")


if __name__ == "__main__":
    unittest.main()
