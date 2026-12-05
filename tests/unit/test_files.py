"""Pruebas de File Intelligence y PCAP con archivos generados localmente."""

from __future__ import annotations

import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.core.files import analyze_file
from app.core.pcap import analyze_pcap
from app.modules.file_intel.module import run as run_file_intel
from app.modules.pcap_intel.module import run as run_pcap_intel
from tests.unit.fake_client import make_ctx
from tests.unit.support import make_settings


def _dns_packet() -> bytes:
    name = b"\x07example\x03com\x00"
    dns = struct.pack(">HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0) + name + struct.pack(">HH", 1, 1)
    udp = struct.pack(">HHHH", 12345, 53, 8 + len(dns), 0) + dns
    total = 20 + len(udp)
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, total, 0, 0, 64, 17, 0, b"\x0a\x00\x00\x01", b"\x08\x08\x08\x08") + udp
    ether = b"\x00\x11\x22\x33\x44\x55" + b"\x66\x77\x88\x99\xaa\xbb" + b"\x08\x00" + ip
    return ether


def _pcap(packet: bytes) -> bytes:
    header = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    record = struct.pack("<IIII", 1, 0, len(packet), len(packet)) + packet
    return header + record


class FileIntelTests(unittest.TestCase):
    def test_text_file_hashes_and_iocs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text("admin@example.com https://evil.example/login", encoding="utf-8")
            result = analyze_file(str(path))
            self.assertEqual(result["type"], "txt")
            self.assertEqual(len(result["hashes"]["sha256"]), 64)
            self.assertIn("admin@example.com", result["iocs"]["emails"])

    def test_zip_macros_are_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("word/vbaProject.bin", b"macro")
                archive.writestr("docProps/core.xml", "<core/>")
            result = analyze_file(str(path))
            self.assertEqual(result["type"], "zip")
            self.assertTrue(result["zip"]["macros"])
            self.assertIn("documento con macros", result["flags"])

    def test_pcap_dns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.pcap"
            path.write_bytes(_pcap(_dns_packet()))
            result = analyze_pcap(str(path))
            self.assertEqual(result["packets"], 1)
            self.assertIn("example.com", result["dns_queries"])
            self.assertEqual(result["protocols"].get("udp"), 1)

    def test_pcapng_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.pcapng"
            path.write_bytes(b"\x0a\x0d\x0d\x0a" + b"\0" * 40)
            with self.assertRaises(ValueError):
                analyze_pcap(str(path))

    def test_uploaded_file_copy_is_removed_after_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = make_settings(Path(tmp))
            uploads = settings.data_dir / "uploads"
            uploads.mkdir(parents=True, exist_ok=True)
            path = uploads / "uploaded-sample.txt"
            path.write_text("demo@example.com", encoding="utf-8")
            result = run_file_intel(
                make_ctx(str(path), lambda *_args: None, target_type="file", settings=settings)
            )
            self.assertEqual(result.status, "ok")
            self.assertFalse(path.exists())

    def test_uploaded_pcap_copy_is_removed_after_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = make_settings(Path(tmp))
            uploads = settings.data_dir / "uploads"
            uploads.mkdir(parents=True, exist_ok=True)
            path = uploads / "uploaded-sample.pcap"
            path.write_bytes(_pcap(_dns_packet()))
            result = run_pcap_intel(
                make_ctx(str(path), lambda *_args: None, target_type="pcap", settings=settings)
            )
            self.assertEqual(result.status, "ok")
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
