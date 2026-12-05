"""Pruebas del esquema común de resultados."""

from __future__ import annotations

import unittest

from app.core.results import ModuleResult, Source, apply_timing


class ResultTests(unittest.TestCase):
    def test_ok_serialization(self):
        result = ModuleResult.ok(
            module="dns",
            target="example.com",
            target_type="domain",
            data={"records": {"A": [{"value": "1.1.1.1", "ttl": 60}]}},
            sources=[Source(name="Cloudflare", url="https://example.test")],
            warnings=["aviso"],
        )
        payload = result.to_dict()
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["module"], "dns")
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["data"]["records"]["A"][0]["ttl"], 60)
        self.assertEqual(payload["sources"][0]["name"], "Cloudflare")
        self.assertEqual(payload["warnings"], ["aviso"])
        self.assertEqual(payload["errors"], [])

    def test_failure_has_code(self):
        result = ModuleResult.failure(
            module="http",
            target="example.com",
            target_type="url",
            code="network_error",
            message="sin conexión",
        )
        self.assertEqual(result.status, "error")
        self.assertEqual(result.to_dict()["errors"], [{"code": "network_error", "message": "sin conexión"}])

    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            ModuleResult(module="x", target="t", target_type="domain", status="running")

    def test_non_dict_data_rejected(self):
        with self.assertRaises(TypeError):
            ModuleResult(module="x", target="t", target_type="domain", data=[])

    def test_timing_override(self):
        result = ModuleResult.ok(module="x", target="t", target_type="domain")
        apply_timing(result, started_at="a", finished_at="b", duration_ms=12)
        self.assertEqual(result.started_at, "a")
        self.assertEqual(result.finished_at, "b")
        self.assertEqual(result.duration_ms, 12)


if __name__ == "__main__":
    unittest.main()
