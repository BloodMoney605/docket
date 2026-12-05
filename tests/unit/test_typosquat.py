"""Pruebas de generación y clasificación de typosquatting."""

from __future__ import annotations

import unittest

from app.modules.typosquat.module import _permutations, _risk, _split_domain


class TyposquatTests(unittest.TestCase):
    def test_domain_split_and_www_normalization(self):
        self.assertEqual(_split_domain("www.google.com"), ("google.com", "google", "com"))
        self.assertEqual(
            _split_domain("www2.example.co.uk"),
            ("example.co.uk", "example", "co.uk"),
        )
        self.assertEqual(_split_domain("example.com"), ("example.com", "example", "com"))

    def test_permutations_include_common_typos(self):
        candidates = _permutations("google.com", "google", "com")
        self.assertIn("gooogle.com", candidates)  # repetición
        self.assertIn("gogle.com", candidates)  # omisión
        self.assertIn("g0ogle.com", candidates)  # homoglifo
        self.assertIn("google.net", candidates)  # TLD
        self.assertNotIn("google.com", candidates)
        self.assertLessEqual(len(candidates), 160)

    def test_clone_risk_flags_brand_and_password_form(self):
        official = {"title": "Google Login"}
        profile = {
            "title": "Google Login",
            "password": True,
            "actions": ["https://collect.example/steal"],
        }
        risk = _risk(official, profile, "google-login.com", 200)
        self.assertTrue(risk["clone_suspected"])
        self.assertTrue(risk["password_form"])
        self.assertTrue(risk["brand_match"])
        self.assertTrue(risk["external_form"])
        self.assertGreaterEqual(risk["risk_score"], 70)
        self.assertEqual(risk["risk_level"], "alto")

    def test_plain_page_is_low_risk(self):
        risk = _risk({"title": "Example"}, {"title": "Example", "password": False}, "examp1e.com", 200)
        self.assertFalse(risk["clone_suspected"])
        self.assertLess(risk["risk_score"], 40)


if __name__ == "__main__":
    unittest.main()
