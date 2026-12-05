"""Integración real opcional para los módulos de dominio y red."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from app.database.repository import Repository
from app.engine.engine import InvestigationEngine

try:
    import app.modules  # noqa: F401
    from app.engine.registry import DEFAULT_REGISTRY
except Exception:  # pragma: no cover
    DEFAULT_REGISTRY = None

from tests.unit.support import make_settings


@unittest.skipUnless(
    os.environ.get("DOCKET_INTEGRATION") == "1",
    "Define DOCKET_INTEGRATION=1 para consultar servicios reales.",
)
class LiveModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.settings = make_settings(
            Path(cls.tmp.name),
            module_timeout=35,
            http_timeout=15,
            max_response_bytes=1_500_000,
            rate_limit_per_second=10,
        )
        cls.settings.ensure_directories()
        cls.repo = Repository(cls.settings.db_path)
        cls.repo.initialize()
        cls.engine = InvestigationEngine(DEFAULT_REGISTRY, cls.repo, cls.settings)

    @classmethod
    def tearDownClass(cls):
        cls.engine.shutdown()
        cls.tmp.cleanup()

    def _module(self, target, name):
        result = self.engine.run_sync(target, modules=[name])
        module = result["modules"][0]
        self.assertIn(module["status"], ("ok", "partial"), module.get("errors"))
        return module

    def test_rdap_domain(self):
        module = self._module("github.com", "rdap")
        self.assertTrue(module["data"].get("events"))

    def test_tls(self):
        module = self._module("github.com", "tls")
        self.assertTrue(module["data"].get("issuer"))
        self.assertIn("sha256", module["data"])

    def test_http(self):
        module = self._module("https://github.com/", "http")
        self.assertEqual(module["data"]["status"], 200)
        self.assertIn("security_score", module["data"])

    def test_ip_intel(self):
        module = self._module("8.8.8.8", "ip_intel")
        self.assertTrue(module["data"]["ips"])


if __name__ == "__main__":
    unittest.main()
