"""Pruebas de inteligencia de IP."""

from __future__ import annotations

import unittest
from urllib.parse import parse_qs, urlsplit

from app.modules.ip_intel.module import run
from tests.unit.fake_client import FakeResponse, make_ctx

GEO = {
    "status": "success",
    "query": "8.8.8.8",
    "country": "United States",
    "city": "Mountain View",
    "isp": "Google LLC",
    "org": "Google Public DNS",
    "as": "AS15169 Google LLC",
    "timezone": "America/Los_Angeles",
    "hosting": False,
    "proxy": False,
}
SHODAN = {
    "ports": [53, 443],
    "hostnames": ["dns.google"],
    "cpes": [],
    "vulns": ["CVE-2020-1234"],
    "tags": [],
}
RDAP = {
    "handle": "NET-8-8-8-0-1",
    "name": "GOGL",
    "startAddress": "8.8.8.0",
    "endAddress": "8.8.8.255",
    "country": "US",
    "entities": [{"roles": ["registrant"], "vcardArray": ["vcard", [["fn", {}, "text", "Google LLC"]]]}],
}


def handler(kind, url, kwargs):
    parsed = urlsplit(url)
    host = parsed.hostname
    query = parse_qs(parsed.query)
    if host == "ip-api.com":
        return GEO, FakeResponse(200)
    if host == "internetdb.shodan.io":
        return SHODAN, FakeResponse(200)
    if host == "rdap.org":
        return RDAP, FakeResponse(200)
    if host in ("cloudflare-dns.com", "dns.google"):
        name = query.get("name", [""])[0]
        rtype = query.get("type", [""])[0]
        if rtype == "PTR":
            return {"Status": 0, "Answer": [{"type": 12, "TTL": 60, "data": "dns.google."}]}, FakeResponse(200)
        if rtype == "A" and name == "example.com":
            return {"Status": 0, "Answer": [{"type": 1, "TTL": 60, "data": "8.8.8.8"}]}, FakeResponse(200)
        return {"Status": 0, "Answer": []}, FakeResponse(200)
    raise AssertionError(f"URL inesperada: {url}")


class IpIntelTests(unittest.TestCase):
    def test_ip(self):
        result = run(make_ctx("8.8.8.8", handler))
        self.assertEqual(result.status, "ok")
        item = result.data["ips"][0]
        self.assertEqual(item["ip"], "8.8.8.8")
        self.assertEqual(item["geo"]["isp"], "Google LLC")
        self.assertIn(53, item["shodan"]["ports"])
        self.assertIn("CVE-2020-1234", item["shodan"]["vulns"])
        self.assertEqual(item["rdap"]["start"], "8.8.8.0")
        self.assertIn("dns.google", item["ptr"])
        self.assertTrue(item["risk"])

    def test_domain_resolution(self):
        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.data["resolved_from"], "example.com")
        self.assertEqual(result.data["ips"][0]["ip"], "8.8.8.8")
        self.assertTrue(result.warnings)

    def test_private_ip_warning(self):
        result = run(make_ctx("192.168.1.10", handler))
        self.assertTrue(any("privadas" in warning for warning in result.warnings))
        self.assertTrue(any("privada" in risk for risk in result.data["ips"][0]["risk"]))

    def test_geo_fallback(self):
        def fallback(kind, url, kwargs):
            if "ip-api.com" in url:
                return None, FakeResponse(500)
            if "ipinfo.io" in url:
                return {
                    "ip": "8.8.8.8",
                    "country": "US",
                    "city": "Mountain View",
                    "org": "AS15169 Google LLC",
                    "loc": "37.4,-122.1",
                    "timezone": "America/Los_Angeles",
                }, FakeResponse(200)
            return handler(kind, url, kwargs)

        result = run(make_ctx("8.8.8.8", fallback))
        self.assertEqual(result.data["ips"][0]["geo"]["source"], "ipinfo.io")


if __name__ == "__main__":
    unittest.main()
