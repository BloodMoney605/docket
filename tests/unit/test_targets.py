"""Pruebas de detección de objetivos y planificación."""

from __future__ import annotations

import unittest

from app.core.errors import ValidationError
from app.core.results import ModuleResult
from app.engine.planner import plan_for, plan_for_modules, validate_mode
from app.engine.registry import ModuleRegistry, ModuleSpec
from app.security.targets import TargetType, build_target, detect_target


def _spec(name: str, types: set[str]) -> ModuleSpec:
    return ModuleSpec(
        name=name,
        label=name,
        description=name,
        target_types=frozenset(types),
        runner=lambda ctx: ModuleResult.ok(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
        ),
    )


def _registry() -> ModuleRegistry:
    registry = ModuleRegistry()
    types = {
        "dns": {"domain"},
        "rdap": {"domain", "ip"},
        "tls": {"domain", "url"},
        "http": {"domain", "url"},
        "subdomains": {"domain"},
        "wayback": {"domain", "url"},
        "ip_intel": {"domain", "ip"},
        "email": {"email"},
        "username": {"username"},
        "mentions": {"username", "text"},
        "github": {"username", "github_repo"},
        "dorks": {"domain", "url", "email", "username", "github_repo", "text"},
    }
    for name, target_types in types.items():
        registry.register(_spec(name, target_types))
    return registry


class TargetDetectionTests(unittest.TestCase):
    def test_detects_each_type(self):
        cases = [
            ("example.com", TargetType.DOMAIN, "example.com"),
            ("https://example.com/x", TargetType.URL, "https://example.com/x"),
            ("user@example.com", TargetType.EMAIL, "user@example.com"),
            ("8.8.8.8", TargetType.IP, "8.8.8.8"),
            ("2001:4860:4860::8888", TargetType.IP, "2001:4860:4860::8888"),
            ("torvalds/linux", TargetType.GITHUB_REPO, "torvalds/linux"),
            ("@torvalds", TargetType.USERNAME, "torvalds"),
            ("torvalds", TargetType.USERNAME, "torvalds"),
            ("John Doe", TargetType.TEXT, "John Doe"),
            ("github.com/torvalds", TargetType.USERNAME, "torvalds"),
            ("https://github.com/torvalds/linux", TargetType.GITHUB_REPO, "torvalds/linux"),
        ]
        for raw, expected_type, expected_value in cases:
            with self.subTest(raw=raw):
                target = detect_target(raw)
                self.assertEqual(target.type, expected_type)
                self.assertEqual(target.value, expected_value)

    def test_github_reserved_path_is_url(self):
        target = detect_target("https://github.com/orgs/example")
        self.assertEqual(target.type, TargetType.URL)

    def test_invalid_targets(self):
        for raw in ("", "   ", "a" * 3000, "example.com\nHost: evil"):
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                detect_target(raw)

    def test_build_explicit_target(self):
        text = build_target("hola mundo", "text")
        self.assertEqual(text.type, TargetType.TEXT)
        self.assertEqual(text.value, "hola mundo")
        domain = build_target("Example.com", "domain")
        self.assertEqual(domain.type, TargetType.DOMAIN)
        self.assertEqual(domain.value, "example.com")
        ip = build_target("8.8.8.8", "ip")
        self.assertEqual(ip.type, TargetType.IP)
        with self.assertRaises(ValidationError):
            build_target("x", "unknown")


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.registry = _registry()

    def test_text_plan_uses_mentions_and_dorks(self):
        target = detect_target("John Doe")
        self.assertEqual(plan_for(target, "fast", self.registry), ["mentions", "dorks"])
        self.assertEqual(plan_for(target, "full", self.registry), ["mentions", "dorks"])

    def test_long_text_does_not_use_mentions(self):
        target = detect_target("John Doe " * 20)
        self.assertEqual(plan_for(target, "fast", self.registry), ["dorks"])

    def test_domain_plans(self):
        target = detect_target("example.com")
        self.assertEqual(
            plan_for(target, "fast", self.registry), ["dns", "rdap", "tls", "http"]
        )
        self.assertEqual(
            plan_for(target, "full", self.registry),
            ["dns", "rdap", "tls", "http", "subdomains", "wayback", "ip_intel", "dorks"],
        )

    def test_plans_filter_unregistered_modules(self):
        registry = ModuleRegistry()
        registry.register(_spec("dns", {"domain"}))
        target = detect_target("example.com")
        self.assertEqual(plan_for(target, "full", registry), ["dns"])

    def test_explicit_modules_and_rejection(self):
        target = detect_target("example.com")
        accepted, rejected = plan_for_modules(target, ["dns", "email", "missing"], self.registry)
        self.assertEqual(accepted, ["dns"])
        self.assertEqual(
            rejected,
            [
                {"module": "email", "reason": "incompatible_target"},
                {"module": "missing", "reason": "unknown_module"},
            ],
        )

    def test_darkweb_module_is_registered_but_unavailable(self):
        import app.modules  # noqa: F401
        from app.engine.registry import DEFAULT_REGISTRY
        spec = DEFAULT_REGISTRY.get("darkweb")
        self.assertIsNotNone(spec)
        self.assertFalse(spec.available)
        self.assertTrue(spec.unavailable_reason)
        self.assertIn("darkweb", DEFAULT_REGISTRY.names())

    def test_modes(self):
        self.assertEqual(validate_mode("FULL"), "full")
        with self.assertRaises(ValidationError):
            validate_mode("deep")


if __name__ == "__main__":
    unittest.main()
