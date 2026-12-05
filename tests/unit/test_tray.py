"""Pruebas del adaptador de bandeja multiplataforma."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from app.core.tray import start_tray


class TrayTests(unittest.TestCase):
    def test_non_windows_does_not_load_win32_apis(self):
        with patch("app.core.tray.sys.platform", "linux"):
            self.assertIsNone(start_tray("http://127.0.0.1:8765/", lambda: None))


if __name__ == "__main__":
    unittest.main()
