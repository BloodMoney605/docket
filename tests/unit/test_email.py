"""Pruebas de Email Intelligence."""

from __future__ import annotations

import json
import unittest
from urllib.parse import parse_qs, urlsplit

from app.modules.email.module import _gravatar, run
from tests.unit.fake_client import FakeResponse, make_ctx


def handler(kind, url, kwargs):
    if kind == "fetch":
        return FakeResponse(404)
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    name = query.get("name", [""])[0]
    rtype = query.get("type", [""])[0]
    answer = []
    if name == "example.com" and rtype == "MX":
        answer = [{"type": 15, "TTL": 300, "data": "10 mail.example.com."}]
    elif name == "example.com" and rtype == "TXT":
        answer = [{"type": 16, "TTL": 300, "data": '"v=spf1 include:_spf.example.com ~all"'}]
    elif name == "_dmarc.example.com" and rtype == "TXT":
        answer = [{"type": 16, "TTL": 300, "data": '"v=DMARC1; p=quarantine; rua=mailto:dmarc@example.com"'}]
    elif name == "google._domainkey.example.com" and rtype == "TXT":
        answer = [{"type": 16, "TTL": 300, "data": '"v=DKIM1; k=rsa; p=abc"'}]
    elif name == "custom._domainkey.example.com" and rtype == "TXT":
        answer = [{"type": 16, "TTL": 300, "data": '"v=DKIM1; k=rsa; p=custom"'}]
    elif name == "example.com" and rtype == "A":
        answer = [{"type": 1, "TTL": 300, "data": "93.184.216.34"}]
    elif name == "example.com" and rtype == "NS":
        answer = [{"type": 2, "TTL": 300, "data": "a.iana-servers.net."}]
    return {"Status": 0, "Answer": answer}, FakeResponse(200)


class EmailTests(unittest.TestCase):
    def test_analysis(self):
        result = run(make_ctx("user@example.com", handler))
        self.assertEqual(result.status, "ok")
        data = result.data
        self.assertEqual(data["mx"][0]["host"], "mail.example.com")
        self.assertTrue(data["spf"]["found"])
        self.assertEqual(data["spf"]["all"], "~all")
        self.assertTrue(data["dmarc"]["found"])
        self.assertEqual(data["dmarc"]["policy"], "quarantine")
        self.assertEqual(data["dkim"][0]["selector"], "google")
        self.assertFalse(data["gravatar"])
        self.assertEqual(data["deliverability"], "probable")
        self.assertIn("93.184.216.34", data["domain_addresses"])
        self.assertEqual(data["security_score"], 95)
        self.assertEqual(data["security_grade"], "A")
        self.assertEqual(len(data["security_checks"]), 5)

    def test_gravatar_profile_details(self):
        def profile(kind, url, kwargs):
            if "/avatar/" in url:
                return FakeResponse(200, body=b"avatar")
            return FakeResponse(
                200,
                body=json.dumps(
                    {
                        "entry": [
                            {
                                "profileUrl": "https://gravatar.com/example",
                                "thumbnailUrl": "https://secure.gravatar.com/avatar/example",
                                "displayName": "Example User",
                                "preferredUsername": "example",
                                "aboutMe": "Bio pública",
                                "currentLocation": "Madrid",
                                "jobTitle": "Analista",
                                "company": "ACME",
                                "accounts": [
                                    {
                                        "domain": "github.com",
                                        "display": "GitHub",
                                        "username": "example",
                                        "url": "https://github.com/example",
                                        "verified": "true",
                                    }
                                ],
                                "urls": [{"title": "Web", "value": "https://example.com"}],
                            }
                        ]
                    }
                ),
                headers={"Content-Type": "application/json"},
            )

        info = _gravatar(make_ctx("user@example.com", profile), "user@example.com")
        self.assertTrue(info["found"])
        self.assertTrue(info["profile"])
        self.assertEqual(info["name"], "Example User")
        self.assertEqual(info["username"], "example")
        self.assertEqual(info["about"], "Bio pública")
        self.assertEqual(info["location"], "Madrid")
        self.assertEqual(info["job_title"], "Analista")
        self.assertEqual(info["company"], "ACME")
        self.assertEqual(info["avatar"], "https://secure.gravatar.com/avatar/example")
        self.assertEqual(info["accounts"][0]["domain"], "github.com")
        self.assertTrue(info["accounts"][0]["verified"])
        self.assertEqual(info["links"][0]["url"], "https://example.com")

    def test_gravatar_uses_profile_url(self):
        def profile(kind, url, kwargs):
            if "/avatar/" in url:
                return FakeResponse(200, body=b"avatar")
            return FakeResponse(
                200,
                body='{"entry":[{"profileUrl":"https://gravatar.com/example"}]}',
                headers={"Content-Type": "application/json"},
            )

        ctx = make_ctx("user@example.com", profile)
        info = _gravatar(ctx, "user@example.com")
        self.assertTrue(info["found"])
        self.assertTrue(info["profile"])
        self.assertEqual(info["url"], "https://gravatar.com/example")

    def test_gravatar_without_public_profile_opens_avatar(self):
        def avatar_only(kind, url, kwargs):
            if "/avatar/" in url:
                return FakeResponse(200, body=b"avatar")
            return FakeResponse(404)

        ctx = make_ctx("user@example.com", avatar_only)
        info = _gravatar(ctx, "user@example.com")
        self.assertTrue(info["found"])
        self.assertFalse(info["profile"])
        self.assertIn("/avatar/", info["url"])

    def test_custom_dkim_selector(self):
        result = run(
            make_ctx("user@example.com", handler, options={"dkim_selector": "custom"})
        )
        self.assertEqual([item["selector"] for item in result.data["dkim"]], ["custom"])

    def test_no_mx_warning(self):
        def no_mx(kind, url, kwargs):
            if kind == "fetch":
                return FakeResponse(404)
            return {"Status": 0, "Answer": []}, FakeResponse(200)

        result = run(make_ctx("user@example.com", no_mx))
        self.assertTrue(any("Sin MX" in warning for warning in result.data["warnings"]))

    def test_all_dns_fail(self):
        def failing(kind, url, kwargs):
            if kind == "fetch":
                return FakeResponse(404)
            raise RuntimeError("sin red")

        result = run(make_ctx("user@example.com", failing))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "dns_unavailable")


if __name__ == "__main__":
    unittest.main()
