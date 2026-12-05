"""Pruebas de clasificación de riesgo de Host Intelligence."""

from __future__ import annotations

import unittest

from app.modules.host_intel.module import _risk


class HostIntelTests(unittest.TestCase):
    def test_risk_detects_sensitive_ports_and_vulns(self):
        ips = [
            {
                "ip": "203.0.113.10",
                "shodan": {
                    "ports": [80, 443, 445, 3389],
                    "vulns": ["CVE-2024-0001", "CVE-2024-0002"],
                    "tags": ["vpn"],
                },
            }
        ]
        http = {
            "status": 200,
            "https": False,
            "server": "nginx",
            "security": {"strict-transport-security": False},
        }
        risk = _risk(ips, http)
        text = " ".join(risk)
        self.assertIn("445", text)
        self.assertIn("3389", text)
        self.assertIn("CVEs", text)
        self.assertIn("HTTP sin HTTPS", text)
        self.assertIn("strict-transport-security", text)

    def test_risk_clean_host(self):
        ips = [{"ip": "203.0.113.11", "shodan": {"ports": [443], "vulns": []}}]
        http = {
            "status": 200,
            "https": True,
            "server": "nginx",
            "security": {
                "strict-transport-security": True,
                "content-security-policy": True,
                "x-frame-options": True,
                "x-content-type-options": True,
                "referrer-policy": True,
            },
        }
        risk = _risk(ips, http)
        self.assertFalse(any("puertos sensibles" in item for item in risk))
        self.assertFalse(any("CVEs" in item for item in risk))
        self.assertFalse(any("HTTP sin HTTPS" in item for item in risk))


if __name__ == "__main__":
    unittest.main()
