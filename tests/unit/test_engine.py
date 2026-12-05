"""Pruebas del motor: concurrencia, timeouts, cancelación, eventos y persistencia."""

from __future__ import annotations

import logging
import tempfile
import threading
import time
import unittest
from pathlib import Path

from app.core.errors import ValidationError
from app.core.results import ModuleResult
from app.database.repository import Repository
from app.engine.engine import InvestigationEngine
from app.engine.events import EventHub
from app.engine.registry import ModuleRegistry, ModuleSpec
from tests.unit.support import make_settings


def _spec(name: str, runner, timeout: float | None = None) -> ModuleSpec:
    return ModuleSpec(
        name=name,
        label=name,
        description=name,
        target_types=frozenset({"domain"}),
        runner=runner,
        timeout=timeout,
    )


def _ok(name: str):
    def runner(ctx):
        return ModuleResult.ok(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data={"module": name},
        )

    return runner


class EngineTests(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.settings = make_settings(
            Path(self.tmp.name),
            max_workers=2,
            module_timeout=1.0,
            github_token="test-secret-token-1234567890",
        )
        self.settings.ensure_directories()
        self.repo = Repository(self.settings.db_path)
        self.repo.initialize()
        self.registry = ModuleRegistry()
        self.hub = EventHub()
        self.engine = InvestigationEngine(
            self.registry, self.repo, self.settings, hub=self.hub
        )

    def test_run_sync_ok(self):
        self.registry.register(_spec("ok", _ok("ok")))
        result = self.engine.run_sync("example.com", modules=["ok"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["target"], "example.com")
        self.assertEqual(result["target_type"], "domain")
        self.assertEqual(result["modules"][0]["status"], "ok")
        self.assertEqual(result["modules"][0]["data"], {"module": "ok"})
        self.assertEqual(self.engine.active_count(), 0)

    def test_partial_when_module_fails(self):
        def boom(ctx):
            raise RuntimeError("fallo controlado")

        self.registry.register(_spec("ok", _ok("ok")))
        self.registry.register(_spec("boom", boom))
        result = self.engine.run_sync("example.com", modules=["ok", "boom"])
        statuses = {item["module"]: item["status"] for item in result["modules"]}
        self.assertEqual(result["status"], "partial")
        self.assertEqual(statuses["ok"], "ok")
        self.assertEqual(statuses["boom"], "error")
        errors = result["modules"][1]["errors"]
        self.assertEqual(errors[0]["code"], "module_error")
        self.assertIn("fallo controlado", errors[0]["message"])

    def test_failed_when_all_modules_fail(self):
        def boom(ctx):
            raise RuntimeError("x")

        self.registry.register(_spec("boom", boom))
        result = self.engine.run_sync("example.com", modules=["boom"])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["modules"][0]["status"], "error")

    def test_module_timeout(self):
        def slow(ctx):
            time.sleep(0.5)
            return ModuleResult.ok(
                module="slow", target=ctx.target.value, target_type=ctx.target.type.value
            )

        self.registry.register(_spec("slow", slow, timeout=0.05))
        result = self.engine.run_sync("example.com", modules=["slow"])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["modules"][0]["status"], "error")
        self.assertEqual(result["modules"][0]["errors"][0]["code"], "module_timeout")

    def test_cancellation_keeps_completed_results(self):
        started = threading.Event()

        def wait_forever(ctx):
            started.set()
            for _ in range(400):
                ctx.check_cancelled()
                time.sleep(0.01)
            return ModuleResult.ok(
                module="wait", target=ctx.target.value, target_type=ctx.target.type.value
            )

        self.registry.register(_spec("ok", _ok("ok")))
        self.registry.register(_spec("wait", wait_forever, timeout=5))
        created = self.engine.start("example.com", modules=["ok", "wait"])
        investigation_id = created["id"]
        self.assertTrue(started.wait(timeout=2))
        # El módulo rápido tiene que haber terminado antes de cancelar. En un
        # runner lento la cancelación puede llegar primero y el resultado
        # quedaría en "cancelled" sin que eso sea un fallo del motor.
        deadline = time.time() + 3
        finished = False
        while time.time() < deadline:
            data = self.engine.get(investigation_id) or {}
            current = {item["module"]: item["status"] for item in data.get("modules", [])}
            if current.get("ok") == "ok":
                finished = True
                break
            time.sleep(0.02)
        self.assertTrue(finished, "el módulo rápido no terminó antes de cancelar")
        self.assertTrue(self.engine.cancel(investigation_id))
        deadline = time.time() + 3
        status = None
        while time.time() < deadline:
            data = self.engine.get(investigation_id)
            if data and data["status"] in ("cancelled", "partial", "failed", "completed"):
                status = data["status"]
                break
            time.sleep(0.05)
        self.assertEqual(status, "cancelled")
        data = self.engine.get(investigation_id)
        self.assertTrue(data["cancel_requested"])
        statuses = {item["module"]: item["status"] for item in data["modules"]}
        self.assertEqual(statuses["ok"], "ok")
        self.assertEqual(statuses["wait"], "cancelled")

    def test_events_are_published(self):
        self.registry.register(_spec("ok", _ok("ok")))
        result = self.engine.run_sync("example.com", modules=["ok"])
        events = self.hub.channel(result["id"]).snapshot()
        types = [event.type for event in events]
        self.assertIn("investigation.started", types)
        self.assertIn("module.started", types)
        self.assertIn("module.finished", types)
        self.assertIn("investigation.finished", types)
        self.assertEqual(types[-1], "investigation.finished")
        final = events[-1].payload
        self.assertEqual(final["status"], "completed")

    def test_concurrency_limit(self):
        lock = threading.Lock()
        state = {"active": 0, "max": 0}

        def make_runner():
            def runner(ctx):
                with lock:
                    state["active"] += 1
                    state["max"] = max(state["max"], state["active"])
                time.sleep(0.1)
                with lock:
                    state["active"] -= 1
                return ModuleResult.ok(
                    module="c", target=ctx.target.value, target_type=ctx.target.type.value
                )

            return runner

        for name in ("c1", "c2", "c3", "c4"):
            self.registry.register(_spec(name, make_runner()))
        result = self.engine.run_sync("example.com", modules=["c1", "c2", "c3", "c4"])
        self.assertEqual(result["status"], "completed")
        self.assertLessEqual(state["max"], 2)
        self.assertEqual(state["max"], 2)

    def test_unknown_and_incompatible_modules_are_reported(self):
        self.registry.register(_spec("ok", _ok("ok")))
        result = self.engine.run_sync("example.com", modules=["ok", "missing"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["rejected"], [{"module": "missing", "reason": "unknown_module"}])
        with self.assertRaises(ValidationError):
            self.engine.start("example.com", modules=["missing"])

    def test_plans_are_used_when_no_modules_are_given(self):
        for name in ("dns", "rdap", "tls", "http"):
            self.registry.register(_spec(name, _ok(name)))
        result = self.engine.run_sync("example.com", mode="fast")
        self.assertEqual(
            [item["module"] for item in result["modules"]],
            ["dns", "rdap", "tls", "http"],
        )
        self.assertEqual(result["status"], "completed")

    def test_automatic_dorks_can_be_added_or_disabled(self):
        self.registry.register(_spec("dns", _ok("dns")))
        self.registry.register(
            ModuleSpec(
                name="dorks",
                label="Dorks",
                description="dorks",
                target_types=frozenset({"domain"}),
                runner=_ok("dorks"),
            )
        )
        with_dorks = self.engine.run_sync("example.com", mode="fast")
        self.assertEqual(
            [item["module"] for item in with_dorks["modules"]], ["dns", "dorks"]
        )
        without = self.engine.run_sync(
            "example.com", mode="fast", include_dorks=False
        )
        self.assertEqual([item["module"] for item in without["modules"]], ["dns"])

    def test_secret_redaction_in_module_errors(self):
        secret = self.settings.github_token

        def leak(ctx):
            raise RuntimeError(f"fallo con {secret}")

        self.registry.register(_spec("leak", leak))
        result = self.engine.run_sync("example.com", modules=["leak"])
        message = result["modules"][0]["errors"][0]["message"]
        self.assertNotIn(secret, message)
        self.assertIn("[REDACTED]", message)

    def test_timeout_frees_slot_for_queued_modules(self):
        def slow(ctx):
            time.sleep(0.5)
            return ModuleResult.ok(
                module="slow", target=ctx.target.value, target_type=ctx.target.type.value
            )

        self.registry.register(_spec("slow", slow, timeout=0.05))
        self.registry.register(_spec("ok", _ok("ok")))
        self.settings = make_settings(
            Path(self.tmp.name), max_workers=1, module_timeout=1.0
        )
        engine = InvestigationEngine(self.registry, self.repo, self.settings, hub=self.hub)
        started = time.monotonic()
        result = engine.run_sync("example.com", modules=["slow", "ok"])
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 2.0)
        statuses = {item["module"]: item["status"] for item in result["modules"]}
        self.assertEqual(statuses["slow"], "error")
        self.assertEqual(statuses["ok"], "ok")
        self.assertEqual(result["status"], "partial")

    def test_cancel_unknown_returns_false(self):
        self.assertFalse(self.engine.cancel(99999))


if __name__ == "__main__":
    unittest.main()
