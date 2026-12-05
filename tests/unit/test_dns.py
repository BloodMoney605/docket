"""Pruebas del módulo DNS con respuestas DoH simuladas."""

from __future__ import annotations

import atexit
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.core.errors import UpstreamError
from app.engine.context import ModuleContext
from app.modules.dns.module import TYPE_IDS, run
from app.security.targets import detect_target
from tests.unit.support import make_settings

ANSWERS = {
    "A": ("93.184.216.34", 300),
    "AAAA": ("2606:2800:220:1:248:1893:25c8:1946", 300),
    "MX": ("10 mail.example.com.", 3600),
    "NS": ("a.iana-servers.net.", 86400),
    "TXT": ('"v=spf1 -all"', 120),
    "SOA": ("ns.icann.org. noc.dns.icann.org. 2024010101 7200 3600 1209600 3600", 3600),
    "CNAME": ("www.example.com.", 300),
    "CAA": ('0 issue "letsencrypt.org"', 300),
}


class FakeResponse:
    def __init__(self, status: int = 200):
        self.status = status


class FakeClient:
    def __init__(self, handler):
        self.handler = handler

    def get_json(self, url: str, **kwargs):
        parsed = urlsplit(url)
        rtype = parse_qs(parsed.query).get("type", [""])[0]
        return self.handler(parsed.hostname or "", rtype)


_TMP = tempfile.TemporaryDirectory()
atexit.register(_TMP.cleanup)


def make_context(handler) -> ModuleContext:
    settings = make_settings(Path(_TMP.name), module_timeout=5)
    return ModuleContext(
        target=detect_target("example.com"),
        settings=settings,
        client=FakeClient(handler),
        deadline=time.monotonic() + 4,
    )


def ok_handler(provider: str, rtype: str):
    value, ttl = ANSWERS[rtype]
    return (
        {
            "Status": 0,
            "Answer": [{"name": "example.com.", "type": TYPE_IDS[rtype], "TTL": ttl, "data": value}],
        },
        FakeResponse(200),
    )


class DnsModuleTests(unittest.TestCase):
    def test_records_and_ttl(self):
        result = run(make_context(ok_handler))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["records"]["A"][0], {"value": "93.184.216.34", "ttl": 300})
        self.assertEqual(result.data["records"]["TXT"][0]["value"], "v=spf1 -all")
        self.assertEqual(result.data["records"]["MX"][0]["ttl"], 3600)
        self.assertIn("93.184.216.34", result.data["addresses"])
        self.assertTrue(any(source.name == "Cloudflare DoH" for source in result.sources))
        self.assertEqual(result.errors, [])

    def test_fallback_provider(self):
        def handler(provider: str, rtype: str):
            if provider == "cloudflare-dns.com":
                return {}, FakeResponse(503)
            value, ttl = ANSWERS[rtype]
            return (
                {
                    "Status": 0,
                    "Answer": [{"type": TYPE_IDS[rtype], "TTL": ttl, "data": value}],
                },
                FakeResponse(200),
            )

        result = run(make_context(handler))
        self.assertEqual(result.status, "ok")
        self.assertTrue(any(source.name == "Google DoH" for source in result.sources))
        self.assertEqual(result.errors, [])

    def test_nxdomain_is_a_warning(self):
        def handler(provider: str, rtype: str):
            return {"Status": 3}, FakeResponse(200)

        result = run(make_context(handler))
        self.assertEqual(result.status, "ok")
        self.assertTrue(any("NXDOMAIN" in warning for warning in result.warnings))
        self.assertEqual(result.data["records"], {})

    def test_all_providers_fail(self):
        def handler(provider: str, rtype: str):
            raise UpstreamError("sin red")

        result = run(make_context(handler))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "dns_unavailable")
        self.assertTrue(result.errors)


if __name__ == "__main__":
    unittest.main()
