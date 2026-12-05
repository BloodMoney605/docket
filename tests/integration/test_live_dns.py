"""Prueba de integración real, desactivada por defecto.

Ejecutar con:
    DOCKET_INTEGRATION=1 python -m unittest discover -s tests/integration -t .
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from app.database.repository import Repository
from app.engine.engine import InvestigationEngine

try:
    import app.modules  # noqa: F401  (registra los módulos)
    from app.engine.registry import DEFAULT_REGISTRY
except Exception:  # pragma: no cover
    DEFAULT_REGISTRY = None

from tests.unit.support import make_settings


@unittest.skipUnless(
    os.environ.get("DOCKET_INTEGRATION") == "1",
    "Define DOCKET_INTEGRATION=1 para consultar servicios reales.",
)
class LiveDnsIntegrationTest(unittest.TestCase):
    def test_example_com_dns(self):
        self.assertIsNotNone(DEFAULT_REGISTRY)
        with tempfile.TemporaryDirectory() as tmp:
            settings = make_settings(
                Path(tmp),
                module_timeout=20,
                http_timeout=10,
                rate_limit_per_second=10,
            )
            settings.ensure_directories()
            repository = Repository(settings.db_path)
            repository.initialize()
            engine = InvestigationEngine(DEFAULT_REGISTRY, repository, settings)
            result = engine.run_sync("example.com", modules=["dns"])
            module = result["modules"][0]
            self.assertIn(module["status"], ("ok", "partial"))
            self.assertTrue(module["data"].get("records", {}).get("A"))


if __name__ == "__main__":
    unittest.main()
