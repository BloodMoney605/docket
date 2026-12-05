"""Pruebas del módulo Países."""

from __future__ import annotations

import unittest

from app.modules.paises.module import run
from tests.unit.fake_client import make_ctx


class PaisesTests(unittest.TestCase):
    def test_directory_is_in_development(self):
        result = run(make_ctx("paises", lambda kind, url, kwargs: None, target_type="text"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["status"], "en desarrollo")
        self.assertTrue(result.data["countries"])
        argentina = next(item for item in result.data["countries"] if item["country"] == "Argentina")
        self.assertEqual(argentina["status"], "en desarrollo")
        names = {source["name"] for source in argentina["sources"]}
        self.assertTrue(any("SETI AFIP" in name for name in names))
        self.assertTrue(any("Nosis" in name for name in names))
        self.assertFalse(any("Dateas" in name for name in names))
        self.assertFalse(any("Boletín Oficial" in name for name in names))
        seti = next(source for source in argentina["sources"] if "SETI AFIP" in source["name"])
        self.assertIn("ConsultaConstanciaAction", seti["url"])
        self.assertIn("Domicilio fiscal", seti["data"])
        nosis = next(source for source in argentina["sources"] if "Nosis" in source["name"])
        self.assertIn("DNI", nosis["data"])
        self.assertIn("informes.nosis.com", nosis["url"])
        self.assertEqual(argentina["sources"][0]["name"], nosis["name"])
        by_country = {item["country"]: item for item in result.data["countries"]}
        for country in ("Chile", "Uruguay", "Brasil", "España", "México"):
            self.assertIn(country, by_country)
            self.assertTrue(by_country[country]["sources"], f"{country} sin fuentes")
            for source in by_country[country]["sources"]:
                self.assertTrue(source["url"].startswith("https://"))
                self.assertTrue(source["description"])
                self.assertTrue(source["data"])
        self.assertIn("SII", by_country["Chile"]["sources"][0]["name"])
        self.assertIn("DGI", by_country["Uruguay"]["sources"][0]["name"])
        self.assertIn("CNPJ", by_country["Brasil"]["sources"][1]["name"])
        self.assertIn("Agencia Tributaria", by_country["España"]["sources"][0]["name"])
        self.assertTrue(any("Catastro" in source["name"] for source in by_country["España"]["sources"]))
        self.assertIn("CURP", by_country["México"]["sources"][0]["name"])
        self.assertTrue(result.warnings)


if __name__ == "__main__":
    unittest.main()
