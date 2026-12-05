"""Pruebas de configuración y secretos."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.core.config import Settings
from app.core.errors import ConfigError


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_dir = Path(self.tmp.name) / "data"
        self.missing = Path(self.tmp.name) / "missing.env"

    def test_defaults(self):
        settings = Settings.load(
            env={"DOCKET_DATA_DIR": str(self.data_dir)}, env_file=self.missing
        )
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 8765)
        self.assertEqual(settings.data_dir, self.data_dir)
        self.assertEqual(settings.db_path, self.data_dir / "docket.db")
        self.assertFalse(settings.github_token)

    def test_env_file_and_environment_precedence(self):
        env_file = Path(self.tmp.name) / ".env"
        env_file.write_text(
            "DOCKET_PORT=9999\nGITHUB_TOKEN=from-file-secret\n", encoding="utf-8"
        )
        settings = Settings.load(
            env={
                "DOCKET_DATA_DIR": str(self.data_dir),
                "DOCKET_PORT": "8000",
            },
            env_file=env_file,
        )
        self.assertEqual(settings.port, 8000)
        self.assertEqual(settings.github_token, "from-file-secret")
        public = settings.public_dict()
        self.assertTrue(public["github_configured"])
        self.assertNotIn("from-file-secret", str(public))
        self.assertIn("from-file-secret", settings.redaction_values())

    def test_remote_binding_requires_explicit_opt_in_and_token(self):
        base = {"DOCKET_DATA_DIR": str(self.data_dir), "DOCKET_HOST": "0.0.0.0"}
        with self.assertRaises(ConfigError):
            Settings.load(env=base, env_file=self.missing)
        with self.assertRaises(ConfigError):
            Settings.load(
                env={**base, "DOCKET_ALLOW_REMOTE": "1", "DOCKET_API_TOKEN": "short"},
                env_file=self.missing,
            )
        settings = Settings.load(
            env={
                **base,
                "DOCKET_ALLOW_REMOTE": "1",
                "DOCKET_API_TOKEN": "x" * 32,
            },
            env_file=self.missing,
        )
        self.assertTrue(settings.auth_required)

    def test_container_mode_allows_non_loopback(self):
        base = {
            "DOCKET_DATA_DIR": str(self.data_dir),
            "DOCKET_HOST": "0.0.0.0",
            "DOCKET_CONTAINER": "1",
        }
        settings = Settings.load(env=base, env_file=self.missing)
        self.assertTrue(settings.container_mode)
        self.assertTrue(settings.allow_remote)
        self.assertFalse(settings.auth_required)

        protected = Settings.load(
            env={**base, "DOCKET_API_TOKEN": "x" * 32}, env_file=self.missing
        )
        self.assertTrue(protected.auth_required)
        with self.assertRaises(ConfigError):
            Settings.load(
                env={**base, "DOCKET_API_TOKEN": "short"}, env_file=self.missing
            )

    def test_invalid_values(self):
        with self.assertRaises(ConfigError):
            Settings.load(
                env={"DOCKET_DATA_DIR": str(self.data_dir), "DOCKET_PORT": "70000"},
                env_file=self.missing,
            )
        with self.assertRaises(ConfigError):
            Settings.load(
                env={"DOCKET_DATA_DIR": str(self.data_dir), "DOCKET_MAX_WORKERS": "0"},
                env_file=self.missing,
            )

    def test_direct_settings_defaults_db_path(self):
        settings = Settings(data_dir=self.data_dir)
        self.assertEqual(settings.db_path, self.data_dir / "docket.db")

    def test_ensure_directories(self):
        settings = Settings(data_dir=self.data_dir)
        settings.ensure_directories()
        self.assertTrue(self.data_dir.is_dir())


if __name__ == "__main__":
    unittest.main()
