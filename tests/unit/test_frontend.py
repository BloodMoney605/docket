"""Pruebas estáticas del frontend: sintaxis JS, i18n y toggle de idioma."""

from __future__ import annotations

import collections
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "app" / "frontend" / "static"
JS_FILES = [
    STATIC / "api.js",
    STATIC / "app.js",
    STATIC / "background.js",
    STATIC / "i18n.js",
    STATIC / "render.js",
]


class FrontendSyntaxTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js no está instalado")
    def test_javascript_syntax(self):
        node = shutil.which("node")
        for path in JS_FILES:
            result = subprocess.run(
                [node, "--check", str(path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(
                result.returncode,
                0,
                f"{path.name}: {result.stderr.strip()}",
            )

    def test_i18n_has_no_duplicate_keys(self):
        text = (STATIC / "i18n.js").read_text(encoding="utf-8")
        start = text.index("const EN = {")
        end = text.index("\n};", start)
        block = text[start:end]
        keys = re.findall(
            r'^\s*(?:"([^"]+)"|([A-Za-z_][\w]*))\s*:', block, re.M
        )
        names = [quoted or bare for quoted, bare in keys]
        duplicates = [key for key, count in collections.Counter(names).items() if count > 1]
        self.assertEqual(duplicates, [], f"claves duplicadas: {duplicates}")

    def test_language_toggle_is_wired(self):
        index = (ROOT / "app" / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="lang-toggle"', index)
        self.assertIn('id="lang-label"', index)
        self.assertIn("/static/i18n.js", index)

    def test_exactly_fifteen_docket_backgrounds(self):
        backgrounds = list((STATIC / "backgrounds").glob("bg-*.jpg"))
        self.assertEqual(len(backgrounds), 15)

    def test_docket_brand_and_malvinas_marker(self):
        index = (ROOT / "app" / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Docket", index)
        self.assertIn("Malvinas Argentinas", index)


if __name__ == "__main__":
    unittest.main()
