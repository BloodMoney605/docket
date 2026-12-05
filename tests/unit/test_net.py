"""Pruebas del cliente HTTP seguro y de las defensas SSRF."""

from __future__ import annotations

import gzip
import json
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from app.core.errors import CancelledError, SecurityError, UpstreamError, ValidationError
from app.security.net import (
    HostRateLimiter,
    SafeHTTPClient,
    _PinnedHTTPConnection,
    is_public_ip,
    resolve_public_ips,
    validate_fetch_url,
)
from tests.unit.support import make_settings


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    retry_lock = threading.Lock()
    retry_count = 0

    def log_message(self, fmt, *args):  # noqa: A003
        return

    def _send(self, status: int, body: bytes = b"", headers: dict | None = None):
        self.send_response(status)
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self._send(200, b"")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self._send(200, b"hola", {"Content-Type": "text/plain; charset=utf-8"})
        elif path == "/json":
            self._send(200, json.dumps({"ok": True}).encode(), {"Content-Type": "application/json"})
        elif path == "/404":
            self._send(404, b"no")
        elif path == "/redirect":
            self._send(302, b"", {"Location": "/final"})
        elif path == "/final":
            self._send(200, b"final")
        elif path == "/loop":
            self._send(302, b"", {"Location": "/loop"})
        elif path == "/big":
            self._send(200, b"A" * 5000)
        elif path == "/gzip":
            raw = gzip.compress(b"hello" * 500)
            self._send(200, raw, {"Content-Encoding": "gzip"})
        elif path == "/retry":
            with self.retry_lock:
                type(self).retry_count += 1
                count = type(self).retry_count
            if count <= 2:
                self._send(500, b"fail")
            else:
                self._send(200, b"ok")
        else:
            self._send(404, b"?")


class NetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _Handler.retry_count = 0
        self.settings = make_settings(
            Path(self.tmp.name),
            max_redirects=2,
            retries=0,
            http_timeout=2.0,
            rate_limit_per_second=100.0,
        )
        self.client = SafeHTTPClient(
            self.settings, allow_private=True, sleep=lambda _: None
        )

    def test_basic_get(self):
        response = self.client.fetch(self.base + "/")
        self.assertEqual(response.status, 200)
        self.assertIn("hola", response.text)
        self.assertEqual(response.final_url, self.base + "/")

    def test_404_is_returned_as_data(self):
        response = self.client.fetch(self.base + "/404")
        self.assertEqual(response.status, 404)

    def test_redirect_chain(self):
        response = self.client.fetch(self.base + "/redirect")
        self.assertEqual(response.status, 200)
        self.assertTrue(response.final_url.endswith("/final"))
        self.assertEqual(len(response.redirects), 1)

    def test_redirect_loop_is_rejected(self):
        with self.assertRaises(UpstreamError):
            self.client.fetch(self.base + "/loop")

    def test_body_truncation(self):
        response = self.client.fetch(self.base + "/big", max_bytes=100)
        self.assertEqual(len(response.body), 100)
        self.assertTrue(response.truncated)

    def test_gzip_decompression(self):
        response = self.client.fetch(self.base + "/gzip", max_bytes=10_000)
        self.assertIn("hello", response.text)
        self.assertGreater(len(response.body), 1000)

    def test_json(self):
        data, response = self.client.get_json(self.base + "/json")
        self.assertEqual(data, {"ok": True})
        self.assertEqual(response.status, 200)

    def test_invalid_json(self):
        with self.assertRaises(UpstreamError):
            self.client.get_json(self.base + "/")

    def test_retry_with_backoff(self):
        fake_clock = {"value": 0.0}

        def tick():
            fake_clock["value"] += 1.0
            return fake_clock["value"]

        with mock.patch("app.security.net.time.monotonic", side_effect=tick):
            response = self.client.fetch(self.base + "/retry", retries=2)
        self.assertEqual(response.status, 200)
        self.assertEqual(_Handler.retry_count, 3)

    def test_private_target_blocked_by_default(self):
        client = SafeHTTPClient(self.settings)
        with self.assertRaises(SecurityError):
            client.fetch(self.base + "/")

    def test_metadata_target_blocked(self):
        client = SafeHTTPClient(self.settings)
        with self.assertRaises(SecurityError):
            client.fetch("http://169.254.169.254/latest/meta-data/")

    def test_invalid_scheme(self):
        with self.assertRaises(ValidationError):
            self.client.fetch("file:///etc/passwd")

    def test_public_ip_classifier(self):
        self.assertTrue(is_public_ip("8.8.8.8"))
        self.assertTrue(is_public_ip("2606:4700:4700::1111"))
        for private in (
            "127.0.0.1",
            "10.0.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "100.64.0.1",
            "198.18.0.1",
            "0.0.0.0",
            "2001:db8::1",
            "fc00::1",
            "fe80::1",
            "::1",
        ):
            with self.subTest(private=private):
                self.assertFalse(is_public_ip(private))

    def test_mixed_dns_answers_are_rejected(self):
        answers = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 80)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 80)),
        ]
        with mock.patch("app.security.net.socket.getaddrinfo", return_value=answers):
            with self.assertRaises(SecurityError):
                resolve_public_ips("evil.example", 80, False)

    def test_connection_pins_resolved_ip(self):
        connection = _PinnedHTTPConnection("example.com", 80, "93.184.216.34", 1)
        sentinel = object()
        with mock.patch("app.security.net.socket.create_connection", return_value=sentinel) as patched:
            result = connection._create_connection(("example.com", 80), 1, None)
        self.assertIs(result, sentinel)
        patched.assert_called_once_with(("93.184.216.34", 80), 1, None)

    def test_rate_limiter_cancellation(self):
        event = threading.Event()
        event.set()
        limiter = HostRateLimiter(1.0)
        with self.assertRaises(CancelledError):
            limiter.wait("example.com", event)

    def test_cancel_before_fetch(self):
        event = threading.Event()
        event.set()
        with self.assertRaises(CancelledError):
            self.client.fetch(self.base + "/", cancel=event)

    def test_validate_fetch_url_blocks_private(self):
        with self.assertRaises(SecurityError):
            validate_fetch_url("http://10.1.2.3/")
        self.assertEqual(validate_fetch_url(f"{self.base}/", allow_private=True).port, self.port)

    def test_doh_fallback_when_system_dns_fails(self):
        import io
        import json as jsonlib

        def fake_urlopen(request, timeout=8):
            query = parse_qs(urlsplit(request.full_url).query)
            rtype = query.get("type", [""])[0]
            answer = [{"type": 1, "data": "93.184.216.34"}] if rtype == "A" else []
            payload = jsonlib.dumps({"Status": 0, "Answer": answer}).encode()
            return io.BytesIO(payload)

        with mock.patch(
            "app.security.net.socket.getaddrinfo", side_effect=socket.gaierror
        ), mock.patch(
            "app.security.net.urllib.request.urlopen", side_effect=fake_urlopen
        ):
            ips = resolve_public_ips("blocked.example", 443)
        self.assertEqual(ips, ["93.184.216.34"])


if __name__ == "__main__":
    unittest.main()
