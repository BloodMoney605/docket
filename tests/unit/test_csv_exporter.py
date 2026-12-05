"""Pruebas del exportador CSV."""

from __future__ import annotations

import unittest

from app.exporters.csv_exporter import csv_filename, export_csv


class CsvExporterTests(unittest.TestCase):
    def test_export_flattens_modules(self):
        data = {
            "id": 7,
            "target": "example.com",
            "modules": [
                {
                    "module": "dns",
                    "status": "ok",
                    "data": {"domain": "example.com", "addresses": ["1.1.1.1", "2.2.2.2"]},
                }
            ],
        }
        text = export_csv(data)
        self.assertIn("module,status,path,value", text)
        self.assertIn("dns,ok,domain,example.com", text)
        self.assertIn("dns,ok,addresses[0],1.1.1.1", text)
        self.assertIn("docket-example.com-7.csv", csv_filename(data))
