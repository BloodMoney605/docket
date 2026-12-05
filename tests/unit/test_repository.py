"""Pruebas del repositorio SQLite."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.database.repository import Repository


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = Path(self.tmp.name) / "nested" / "test.db"
        self.repo = Repository(self.db_path)
        self.repo.initialize()

    def _create(self, target="example.com", target_type="domain", modules=("dns",)):
        return self.repo.create_investigation(target, target_type, "fast", list(modules))

    def _complete(self, investigation_id, module="dns", status="ok"):
        payload = {
            "status": status,
            "started_at": "2026-01-01T00:00:00+00:00",
            "finished_at": "2026-01-01T00:00:01+00:00",
            "duration_ms": 1000,
            "sources": [{"name": "test", "url": "https://example.test", "retrieved_at": ""}],
            "data": {"value": 1},
            "warnings": ["w"],
            "errors": [] if status == "ok" else [{"code": "x", "message": "fallo"}],
        }
        self.repo.complete_module(investigation_id, module, payload)

    def test_initialize_creates_database(self):
        self.assertTrue(self.db_path.is_file())

    def test_create_and_read(self):
        investigation_id = self._create()
        data = self.repo.get_investigation(investigation_id)
        self.assertIsNotNone(data)
        self.assertEqual(data["status"], "queued")
        self.assertEqual(data["target"], "example.com")
        self.assertEqual(len(data["modules"]), 1)
        self.assertEqual(data["modules"][0]["status"], "queued")

    def test_full_lifecycle(self):
        investigation_id = self._create(modules=("dns", "http"))
        self.repo.start_investigation(investigation_id)
        self.repo.mark_module_started(investigation_id, "dns")
        self._complete(investigation_id, "dns", "ok")
        self._complete(investigation_id, "http", "error")
        self.repo.finish_investigation(investigation_id, "partial", duration_ms=1500)
        data = self.repo.get_investigation(investigation_id)
        self.assertEqual(data["status"], "partial")
        self.assertEqual(data["duration_ms"], 1500)
        self.assertEqual(data["modules"][0]["data"], {"value": 1})
        self.assertEqual(data["modules"][1]["status"], "error")
        self.assertEqual(data["modules"][1]["errors"][0]["code"], "x")

    def test_search_and_filters(self):
        first = self._create("100% real", "domain", ("dns",))
        second = self._create("100X real", "email", ("email", "dorks"))
        self._complete(first, "dns")
        self._complete(second, "email")
        self._complete(second, "dorks")

        result = self.repo.list_investigations(query="100%")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["id"], first)

        result = self.repo.list_investigations(target_type="email")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["id"], second)

        result = self.repo.list_investigations(module="dorks")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["id"], second)

        result = self.repo.list_investigations(date_from="2000-01-01", date_to="2999-01-01")
        self.assertEqual(result["total"], 2)

        result = self.repo.list_investigations(limit=1, offset=1)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["total"], 2)

    def test_cancel_flag(self):
        investigation_id = self._create()
        self.repo.request_cancel(investigation_id)
        data = self.repo.get_investigation(investigation_id)
        self.assertTrue(data["cancel_requested"])

    def test_delete_cascades(self):
        investigation_id = self._create(modules=("dns", "http"))
        self.assertTrue(self.repo.delete_investigation(investigation_id))
        self.assertIsNone(self.repo.get_investigation(investigation_id))
        with self.repo._connect() as connection:
            count = connection.execute("SELECT COUNT(*) FROM module_results").fetchone()[0]
        self.assertEqual(count, 0)

    def test_delete_all(self):
        self._create("a.com")
        self._create("b.com")
        self.assertEqual(self.repo.count(), 2)
        self.assertEqual(self.repo.delete_all(), 2)
        self.assertEqual(self.repo.count(), 0)


if __name__ == "__main__":
    unittest.main()
