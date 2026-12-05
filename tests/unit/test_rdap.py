"""Pruebas RDAP."""

from __future__ import annotations

import unittest

from app.modules.rdap.module import run
from app.core.errors import UpstreamError
from tests.unit.fake_client import FakeResponse, make_ctx

DOMAIN = {
    "handle": "2336799_DOMAIN_COM-VRSN",
    "ldhName": "example.com",
    "status": ["client transfer prohibited"],
    "events": [
        {"eventAction": "registration", "eventDate": "1995-08-14T04:00:00Z"},
        {"eventAction": "expiration", "eventDate": "2030-08-13T04:00:00Z"},
    ],
    "entities": [
        {
            "roles": ["registrar"],
            "handle": "376",
            "vcardArray": [
                "vcard",
                [
                    ["fn", {}, "text", "Registrar X"],
                    ["org", {}, "text", "Registrar X Inc."],
                    ["email", {}, "text", "abuse@registrar.test"],
                ],
            ],
            "entities": [
                {
                    "roles": ["abuse"],
                    "vcardArray": ["vcard", [["fn", {}, "text", "Abuse"], ["email", {}, "text", "abuse@registrar.test"]]],
                }
            ],
        }
    ],
    "nameservers": [{"ldhName": "A.IANA-SERVERS.NET"}, {"ldhName": "B.IANA-SERVERS.NET"}],
    "secureDNS": {"delegationSigned": True},
}

IP = {
    "handle": "NET-8-8-8-0-1",
    "name": "GOGL",
    "type": "DIRECT ALLOCATION",
    "startAddress": "8.8.8.0",
    "endAddress": "8.8.8.255",
    "country": "US",
    "status": ["active"],
    "entities": [{"roles": ["registrant"], "vcardArray": ["vcard", [["fn", {}, "text", "Google LLC"]]]}],
}


class RdapTests(unittest.TestCase):
    def test_domain(self):
        def handler(kind, url, kwargs):
            self.assertEqual(kind, "get_json")
            return DOMAIN, FakeResponse(200, final_url="https://rdap.test/domain/example.com")

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["registrar"], "Registrar X Inc.")
        self.assertEqual(result.data["abuse_email"], "abuse@registrar.test")
        self.assertEqual(result.data["nameservers"], ["a.iana-servers.net", "b.iana-servers.net"])
        self.assertTrue(result.data["dnssec"])
        self.assertIn("registration", result.data["events"])
        self.assertTrue(result.sources)

    def test_ip(self):
        def handler(kind, url, kwargs):
            return IP, FakeResponse(200, final_url="https://rdap.test/ip/8.8.8.8")

        result = run(make_ctx("8.8.8.8", handler))
        self.assertEqual(result.data["kind"], "ip")
        self.assertEqual(result.data["start_address"], "8.8.8.0")
        self.assertEqual(result.data["country"], "US")

    def test_not_found(self):
        def handler(kind, url, kwargs):
            return None, FakeResponse(404)

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "not_found")

    def test_upstream_failure(self):
        def handler(kind, url, kwargs):
            raise UpstreamError("sin red")

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "rdap_unavailable")


if __name__ == "__main__":
    unittest.main()
