"""Pruebas del módulo Phone Intelligence."""

from __future__ import annotations

import unittest

from app.modules.phone.module import run
from app.security.targets import Target, TargetType, detect_target
from tests.unit.fake_client import make_ctx


class PhoneTests(unittest.TestCase):
    def _ctx(self, phone: str, *, build: bool = True):
        def handler(call, url, kwargs):
            raise AssertionError("Phone module must not use the network")

        if build:
            return make_ctx(phone, handler, target_type="phone")
        target = Target(raw=phone, value=phone, type=TargetType.PHONE)
        return make_ctx(target, handler)

    def test_detect_international_phone(self):
        target = detect_target("+54 9 11 1234-5678")
        self.assertEqual(target.type, TargetType.PHONE)
        self.assertEqual(target.value, "+5491112345678")

    def test_phone_metadata(self):
        result = run(self._ctx("+54 9 11 1234-5678"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["phone"], "+5491112345678")
        self.assertEqual(result.data["country_code"], 54)
        self.assertEqual(result.data["region"], "AR")
        self.assertTrue(result.data["possible"])
        self.assertIn("search_urls", result.data)

    def test_invalid_phone(self):
        result = run(self._ctx("+1 2", build=False))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "invalid_phone")


if __name__ == "__main__":
    unittest.main()
