"""Pruebas de la caja de herramientas."""

from __future__ import annotations

import base64
import json
import unittest

from app.modules.toolbox.module import run
from tests.unit.fake_client import make_ctx


def _b64(obj) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def toolbox(text: str, action: str = "defang", **options):
    handler = lambda kind, url, kwargs: (_ for _ in ()).throw(AssertionError("sin red"))
    ctx = make_ctx(text, handler, options={"action": action, "input": text}, target_type="text")
    return run(ctx)


class ToolboxTests(unittest.TestCase):
    def test_defang_refang(self):
        result = toolbox("https://example.com/a@b.com", "defang")
        self.assertIn("hxxps://example[.]com", result.data["output"])
        self.assertIn("[@]", result.data["output"])
        back = toolbox(result.data["output"], "refang")
        self.assertEqual(back.data["output"], "https://example.com/a@b.com")

    def test_base64_auto_and_decode(self):
        encoded = toolbox("hola", "base64")
        self.assertEqual(encoded.data["output"], "aG9sYQ==")
        decoded = toolbox("aG9sYQ==", "base64")
        self.assertEqual(decoded.data["output"], "hola")

    def test_jwt_decode_warnings(self):
        token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': '123', 'exp': 0})}."
        result = toolbox(token, "jwt")
        self.assertEqual(result.data["algorithm"], "none")
        self.assertFalse(result.data["signature_present"])
        self.assertTrue(any("alg=none" in warning for warning in result.data["warnings"]))
        self.assertTrue(any("vencido" in warning for warning in result.data["warnings"]))

    def test_hash_and_detection(self):
        result = toolbox("abc", "hash")
        self.assertEqual(len(result.data["hashes"]["sha256"]), 64)
        detected = toolbox("d41d8cd98f00b204e9800998ecf8427e", "hash")
        self.assertEqual(detected.data["detected"], "MD5 / NTLM / MD4")

    def test_mac_local_vendor(self):
        result = toolbox("00:50:56:AA:BB:CC", "mac")
        self.assertEqual(result.data["mac"], "00:50:56:AA:BB:CC")
        self.assertEqual(result.data["vendor"], "VMware")
        self.assertEqual(result.data["source"], "tabla local")

    def test_ioc_extraction_and_extract(self):
        text = "Ver https://evil.test/a y 8.8.8.8, mail a@b.com CVE-2024-1234"
        result = toolbox(text, "ioc")
        self.assertGreaterEqual(result.data["counts"]["url"], 1)
        self.assertGreaterEqual(result.data["counts"]["ipv4"], 1)
        self.assertGreaterEqual(result.data["counts"]["email"], 1)
        self.assertGreaterEqual(result.data["counts"]["cve"], 1)
        extracted = toolbox(text, "extract")
        self.assertNotIn("cve", extracted.data["counts"])
        self.assertNotIn("url", extracted.data["counts"])

    def test_url_normalization(self):
        result = toolbox("https://Example.com/a?utm_source=x&b=2&a=1#frag", "url_normalize")
        self.assertEqual(result.data["normalized"], "https://example.com/a?a=1&b=2")
        self.assertEqual(result.data["removed_params"], ["utm_source"])

    def test_invalid_mac(self):
        result = toolbox("no-es-mac", "mac")
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "invalid_input")

    def test_actions_list(self):
        result = toolbox("x", "actions")
        self.assertIn("jwt", result.data["actions"])


if __name__ == "__main__":
    unittest.main()
