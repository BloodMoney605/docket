"""Pruebas del módulo TLS y del parser de certificados."""

from __future__ import annotations

import unittest
from unittest import mock

from app.core.errors import SecurityError, UpstreamError
from app.modules.tls.module import run
from app.security.tlsprobe import _name, _parse_time, host_from_target
from tests.unit.fake_client import make_ctx

FIXTURE = {
    "host": "example.com",
    "port": 443,
    "verified": True,
    "verification_error": "",
    "subject": {"commonName": "example.com"},
    "issuer": {"commonName": "Test CA", "organizationName": "Test"},
    "common_name": "example.com",
    "organization": "",
    "san": ["example.com", "www.example.com"],
    "not_before": "2026-01-01T00:00:00+00:00",
    "not_after": "2026-02-01T00:00:00+00:00",
    "days_left": 5,
    "serial": "01",
    "version": 3,
    "tls_version": "TLSv1.3",
    "cipher": {"name": "TLS_AES_128_GCM_SHA256", "protocol": "TLSv1.3", "bits": 128},
    "sha256": "a" * 64,
    "warnings": ["El certificado vence en 5 días."],
}


class TlsTests(unittest.TestCase):
    def test_module(self):
        with mock.patch("app.modules.tls.module.probe", return_value=FIXTURE):
            result = run(make_ctx("example.com", lambda *args: None, options={"port": 443}))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["tls_version"], "TLSv1.3")
        self.assertIn("El certificado vence", result.warnings[0])

    def test_invalid_port(self):
        result = run(make_ctx("example.com", lambda *args: None, options={"port": 99999}))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "invalid_port")

    def test_blocked_target(self):
        with mock.patch(
            "app.modules.tls.module.probe", side_effect=SecurityError("privada")
        ):
            result = run(make_ctx("example.com", lambda *args: None))
        self.assertEqual(result.errors[0]["code"], "blocked_target")

    def test_upstream_error(self):
        with mock.patch(
            "app.modules.tls.module.probe", side_effect=UpstreamError("sin conexión")
        ):
            result = run(make_ctx("example.com", lambda *args: None))
        self.assertEqual(result.errors[0]["code"], "tls_error")

    def test_helpers(self):
        self.assertEqual(_name([(("commonName", "example.com"),)]), {"commonName": "example.com"})
        parsed = _parse_time("Jan  1 00:00:00 2030 GMT")
        self.assertEqual(parsed.year, 2030)
        self.assertEqual(host_from_target("https://example.com/path"), "example.com")


if __name__ == "__main__":
    unittest.main()
