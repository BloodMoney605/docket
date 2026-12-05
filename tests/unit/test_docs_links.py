"""Comprueba que los enlaces locales de la documentación existan."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = [
    ROOT / "README.md",
    ROOT / "README.es.md",
    ROOT / "SECURITY.md",
    ROOT / "SECURITY.en.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "CONTRIBUTING.en.md",
    ROOT / "CHANGELOG.md",
    ROOT / "CHANGELOG.en.md",
    ROOT / "DESCARGAR-WINDOWS.md",
    ROOT / "DESCARGAR-WINDOWS.en.md",
    *sorted((ROOT / "docs").glob("*.md")),
    *sorted((ROOT / "app" / "frontend").glob("*.md")),
]


class DocsLinksTests(unittest.TestCase):
    def test_local_markdown_links_exist(self):
        missing: list[str] = []
        for path in FILES:
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
                target = match.group(1).strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target = target.split("#", 1)[0]
                if not target:
                    continue
                if not (path.parent / target).resolve().exists():
                    missing.append(f"{path.relative_to(ROOT)} -> {target}")
        self.assertEqual(missing, [], "\n".join(missing))


if __name__ == "__main__":
    unittest.main()
