"""Pruebas de validación crypto local."""

from __future__ import annotations

import unittest

from app.core.crypto import analyze_crypto
from app.engine.registry import DEFAULT_REGISTRY
from app.modules.crypto.module import run
from app.security.targets import TargetType, detect_target
from tests.unit.fake_client import make_ctx


class CryptoTests(unittest.TestCase):
    def test_bitcoin_base58(self):
        result = analyze_crypto("1BoatSLRHtKNngkdXEeobR76b53LETtpyT")
        self.assertTrue(result["valid"])
        self.assertEqual(result["format"], "base58check")
        self.assertEqual(result["network"], "bitcoin")

    def test_bitcoin_bech32(self):
        result = analyze_crypto("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")
        self.assertTrue(result["valid"])
        self.assertEqual(result["network"], "bitcoin")

    def test_ethereum(self):
        result = analyze_crypto("0x52908400098527886E0F7030069857D2E4169EE7")
        self.assertTrue(result["valid"])
        self.assertEqual(result["network"], "ethereum")

    def test_invalid(self):
        self.assertFalse(analyze_crypto("not-an-address")["valid"])

    def test_detect_crypto(self):
        target = detect_target("0x52908400098527886E0F7030069857D2E4169EE7")
        self.assertEqual(target.type, TargetType.CRYPTO)

    def test_module_is_marked_unstable_and_warns(self):
        spec = DEFAULT_REGISTRY.get("crypto")
        self.assertIsNotNone(spec)
        self.assertTrue(spec.available)
        self.assertTrue(spec.unstable)
        ctx = make_ctx(
            "1BoatSLRHtKNngkdXEeobR76b53LETtpyT",
            lambda *args, **kwargs: None,
            target_type="crypto",
        )
        result = run(ctx)
        self.assertEqual(result.status, "ok")
        self.assertTrue(any("inestable" in warning.lower() for warning in result.warnings))


if __name__ == "__main__":
    unittest.main()
