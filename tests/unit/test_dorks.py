"""Pruebas de Google Dorks."""

from __future__ import annotations

import unittest

from app.modules.dorks.module import run
from tests.unit.fake_client import make_ctx


class DorksTests(unittest.TestCase):
    def test_domain_dorks(self):
        result = run(make_ctx("example.com", lambda *args: None, target_type="domain"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["kind"], "domain")
        queries = " ".join(item["query"] for item in result.data["dorks"])
        self.assertIn("site:example.com", queries)
        self.assertIn("ext:pdf", queries)
        self.assertIn("google.com/search", result.data["dorks"][0]["links"]["google"])

    def test_person_dorks(self):
        result = run(make_ctx("Jane Doe", lambda *args: None, target_type="text"))
        self.assertEqual(result.data["kind"], "person")
        self.assertIn('"Jane Doe"', result.data["dorks"][0]["query"])

    def test_url_dorks_use_domain(self):
        result = run(make_ctx("https://example.com/path", lambda *args: None, target_type="url"))
        self.assertEqual(result.data["kind"], "domain")
        self.assertIn("site:example.com", result.data["dorks"][0]["query"])

    def test_links_are_search_engines(self):
        result = run(make_ctx("example.com", lambda *args: None, target_type="domain"))
        for item in result.data["dorks"]:
            self.assertIn("google.com", item["links"]["google"])
            self.assertIn("bing.com", item["links"]["bing"])
            self.assertIn("duckduckgo.com", item["links"]["duckduckgo"])


if __name__ == "__main__":
    unittest.main()
