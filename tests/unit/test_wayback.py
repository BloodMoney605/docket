"""Pruebas Wayback."""

from __future__ import annotations

import unittest

from app.modules.wayback.module import run
from tests.unit.fake_client import FakeResponse, make_ctx

CDX = [
    ["timestamp", "original", "statuscode", "mimetype"],
    ["20200101000000", "https://example.com/", "200", "text/html"],
    ["20220101000000", "https://example.com/", "301", "text/html"],
]


class WaybackTests(unittest.TestCase):
    def test_history(self):
        def handler(kind, url, kwargs):
            if "available" in url:
                return (
                    {"archived_snapshots": {"closest": {"timestamp": "2022", "url": "https://web.archive.org/2022/example.com"}}},
                    FakeResponse(200),
                )
            return CDX, FakeResponse(200)

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["total"], 2)
        self.assertEqual(result.data["first"]["timestamp"], "20200101000000")
        self.assertEqual(result.data["last"]["status"], "301")
        self.assertIn("web.archive.org", result.data["snapshots"][0]["snapshot"])

    def test_cdx_failure_with_availability_is_partial(self):
        def handler(kind, url, kwargs):
            if "available" in url:
                return {"archived_snapshots": {"closest": {"timestamp": "2022"}}}, FakeResponse(200)
            return None, FakeResponse(503)

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.data["closest"]["timestamp"], "2022")
        self.assertTrue(result.errors)

    def test_both_fail(self):
        def handler(kind, url, kwargs):
            return None, FakeResponse(500)

        result = run(make_ctx("example.com", handler))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "wayback_unavailable")


if __name__ == "__main__":
    unittest.main()
