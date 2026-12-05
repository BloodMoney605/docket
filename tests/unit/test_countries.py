"""Pruebas de resolución local de países y perfiles enriquecidos."""

from __future__ import annotations

import unittest

from app.core.countries import country_from_code, country_from_profile, country_from_text


class CountryTests(unittest.TestCase):
    def test_code_and_spanish_alias(self):
        russia = country_from_code("RU")
        self.assertEqual(russia["country_code"], "RU")
        self.assertEqual(russia["country_es"], "Rusia")
        self.assertEqual(country_from_text("Moscow, Rusia")["country_code"], "RU")
        self.assertEqual(country_from_profile({"location": "Buenos Aires, Argentina"})["country_code"], "AR")

    def test_does_not_guess_without_explicit_country(self):
        self.assertIsNone(country_from_text("Moscow"))
        self.assertIsNone(country_from_text(""))
        self.assertIsNone(country_from_profile({"bio": "hello"}))

    def test_country_names_inside_locations(self):
        self.assertEqual(country_from_text("Berlin, Germany")["country_code"], "DE")
        self.assertEqual(country_from_text("Kyiv, Ucrania")["country_code"], "UA")
        self.assertEqual(country_from_text("USA")["country_code"], "US")


if __name__ == "__main__":
    unittest.main()
