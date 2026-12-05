"""Pruebas de exportadores."""

from __future__ import annotations

import unittest

from app.exporters import export_json, export_markdown, filename, markdown_filename

INVESTIGATION = {
    "id": 7,
    "target": "example.com",
    "target_type": "domain",
    "mode": "fast",
    "status": "partial",
    "created_at": "2026-01-01T00:00:00+00:00",
    "duration_ms": 1234,
    "error": None,
    "modules": [
        {
            "module": "dns",
            "status": "ok",
            "started_at": "2026-01-01T00:00:00+00:00",
            "finished_at": "2026-01-01T00:00:01+00:00",
            "duration_ms": 1000,
            "sources": [{"name": "Cloudflare DoH", "url": "https://cloudflare-dns.com"}],
            "data": {"records": {"A": [{"value": "1.1.1.1", "ttl": 60}]}},
            "warnings": ["aviso"],
            "errors": [],
        },
        {
            "module": "http",
            "status": "error",
            "duration_ms": 200,
            "sources": [],
            "data": {},
            "warnings": [],
            "errors": [{"code": "timeout", "message": "sin respuesta"}],
        },
    ],
}


class ExporterTests(unittest.TestCase):
    def test_json(self):
        payload = export_json(INVESTIGATION)
        self.assertEqual(payload["investigation"]["target"], "example.com")
        self.assertIn("exported_at", payload)
        self.assertEqual(payload["schema_version"], 1)
        self.assertTrue(payload["application"]["name"])

    def test_markdown(self):
        text = export_markdown(INVESTIGATION)
        self.assertIn("example.com", text)
        self.assertIn("Cloudflare DoH", text)
        self.assertIn("aviso", text)
        self.assertIn("timeout", text)
        self.assertIn("~~~json", text)
        self.assertIn("1.1.1.1", text)

    def test_filenames(self):
        self.assertEqual(filename(INVESTIGATION), "docket-example.com-7.json")
        self.assertEqual(markdown_filename(INVESTIGATION), "docket-example.com-7.md")
        weird = {**INVESTIGATION, "target": "a/b c"}
        self.assertNotIn("/", filename(weird))
        self.assertNotIn(" ", filename(weird))


if __name__ == "__main__":
    unittest.main()
