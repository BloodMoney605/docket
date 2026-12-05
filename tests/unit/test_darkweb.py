"""Pruebas del módulo Dark Web: visible, pero no utilizable y sin red."""

from __future__ import annotations

import unittest
from pathlib import Path

from app.engine.registry import DEFAULT_REGISTRY
from app.modules.darkweb.module import UNAVAILABLE_REASON, run
from tests.unit.fake_client import make_ctx
from tests.unit.support import make_settings


class DarkWebTests(unittest.TestCase):
    def test_module_is_registered_but_unavailable(self):
        spec = DEFAULT_REGISTRY.get("darkweb")
        self.assertIsNotNone(spec)
        self.assertFalse(spec.available)
        self.assertIn("no es utilizable", spec.unavailable_reason.lower())
        self.assertIn("darkweb", DEFAULT_REGISTRY.names())

    def test_run_always_returns_unavailable_without_network(self):
        def handler(*args, **kwargs):
            raise AssertionError("Dark Web no debe hacer peticiones de red.")

        ctx = make_ctx(
            "consulta de prueba",
            handler,
            settings=make_settings(Path(".")),
            target_type="text",
        )
        result = run(ctx)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "module_unavailable")
        self.assertEqual(result.errors[0]["message"], UNAVAILABLE_REASON)
        self.assertFalse(result.sources)

    def test_unavailable_module_is_not_planned(self):
        from app.engine.planner import plan_for, plan_for_modules
        from app.security.targets import detect_target

        target = detect_target("consulta de prueba")
        self.assertEqual(plan_for(target, "fast", DEFAULT_REGISTRY), ["mentions", "dorks"])
        accepted, rejected = plan_for_modules(target, ["darkweb"], DEFAULT_REGISTRY)
        self.assertEqual(accepted, [])
        self.assertEqual(rejected, [{"module": "darkweb", "reason": "module_unavailable"}])


if __name__ == "__main__":
    unittest.main()
