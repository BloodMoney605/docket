"""Pruebas de descubrimiento de subdominios."""

from __future__ import annotations

import unittest
from urllib.parse import parse_qs, urlsplit

from app.modules.subdomains.module import _enumeration_domain, run
from tests.unit.fake_client import FakeResponse, make_ctx

KNOWN = {"www.example.com", "api.example.com", "mail.example.com", "example.com"}


def handler(kind, url, kwargs):
    parsed = urlsplit(url)
    host = parsed.hostname
    if host == "crt.sh":
        return [
            {
                "name_value": (
                    "www.example.com\n*.api.example.com\nother.test\n"
                    "person@example.com\nbad host.example.com"
                )
            },
        ], FakeResponse(200)
    if host in ("cloudflare-dns.com", "dns.google"):
        query = parse_qs(parsed.query)
        name = query.get("name", [""])[0]
        if name in KNOWN:
            return {
                "Status": 0,
                "Answer": [{"type": 1, "TTL": 60, "data": "93.184.216.34"}],
            }, FakeResponse(200)
        return {"Status": 0}, FakeResponse(200)
    raise AssertionError(f"URL inesperada: {url}")


class SubdomainTests(unittest.TestCase):
    def test_discovers_and_deduplicates(self):
        result = run(make_ctx("example.com", handler, options={"brute": True}))
        self.assertIn(result.status, ("ok", "partial"))
        hosts = {item["host"]: item for item in result.data["hosts"]}
        self.assertIn("www.example.com", hosts)
        self.assertIn("api.example.com", hosts)
        self.assertIn("mail.example.com", hosts)
        self.assertNotIn("other.test", hosts)
        self.assertNotIn("person@example.com", hosts)
        self.assertNotIn("bad host.example.com", hosts)
        self.assertEqual(hosts["www.example.com"]["ips"], ["93.184.216.34"])
        self.assertIn("crt.sh", hosts["www.example.com"]["sources"])
        self.assertIn("dns", hosts["mail.example.com"]["sources"])
        self.assertEqual(result.data["sources"]["crt.sh"], 2)
        self.assertGreaterEqual(result.data["sources"]["dns"], 1)

    def test_crt_failure_is_partial(self):
        def failing(kind, url, kwargs):
            if "crt.sh" in url:
                return None, FakeResponse(503)
            return handler(kind, url, kwargs)

        result = run(make_ctx("example.com", failing, options={"brute": True}))
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.errors[0]["code"], "crt_failed")
        self.assertTrue(result.warnings)

    def test_brute_disabled(self):
        result = run(make_ctx("example.com", handler, options={"brute": False}))
        self.assertEqual(result.data["sources"]["dns"], 0)
        self.assertTrue(any("desactivado" in warning for warning in result.warnings))

    def test_crt_failure_without_brute_is_error_not_crash(self):
        def failing(kind, url, kwargs):
            if "crt.sh" in url:
                return None, FakeResponse(503)
            return handler(kind, url, kwargs)

        result = run(make_ctx("example.com", failing, options={"brute": False}))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "subdomains_unavailable")
        self.assertIn("crt_failed", {error["code"] for error in result.errors})

    def test_www_host_enumerates_base_domain(self):
        self.assertEqual(_enumeration_domain("www.google.com"), "google.com")
        self.assertEqual(_enumeration_domain("www2.example.co.uk"), "example.co.uk")
        self.assertEqual(_enumeration_domain("example.com"), "example.com")

        result = run(make_ctx("www.example.com", handler, options={"brute": True}))
        self.assertEqual(result.data["requested"], "www.example.com")
        self.assertEqual(result.data["domain"], "example.com")
        self.assertTrue(any("normalizó" in warning for warning in result.warnings))
        hosts = {item["host"] for item in result.data["hosts"]}
        self.assertIn("www.example.com", hosts)


if __name__ == "__main__":
    unittest.main()
