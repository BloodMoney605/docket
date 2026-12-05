"""Análisis local de archivos y documentos, sin servicios externos."""

from __future__ import annotations

import hashlib
import math
import re
import struct
import zipfile
from pathlib import Path
from typing import Any

URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}\b", re.I)
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOMAIN_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,63}\b", re.I)
HASH_RE = re.compile(r"\b(?:[a-f0-9]{32}|[a-f0-9]{40}|[a-f0-9]{64})\b", re.I)
PRINTABLE_RE = re.compile(rb"[\x20-\x7e]{4,}")
PDF_META_RE = re.compile(rb"/(Title|Author|Creator|Producer|CreationDate|ModDate)\s*\(([^)]{0,300})\)")

SUSPICIOUS_STRINGS = (
    "powershell", "cmd.exe", "wscript", "cscript", "mshta", "rundll32",
    "regsvr32", "certutil", "bitsadmin", "invoke-webrequest", "downloadstring",
    "frombase64string", "eval(", "createobject", "shellcode", "virtualalloc",
    "writeprocessmemory", "createremotethread", "mimikatz", "keylog",
)


def _entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = [0] * 256
    for byte in data:
        counts[byte] += 1
    length = len(data)
    return round(-sum((count / length) * math.log2(count / length) for count in counts if count), 3)


def _strings(data: bytes, limit: int = 300) -> list[str]:
    values = []
    for match in PRINTABLE_RE.finditer(data):
        value = match.group(0).decode("latin-1", "replace").strip()
        if len(value) >= 4:
            values.append(value)
        if len(values) >= limit:
            break
    return values


def _iocs(strings: list[str]) -> dict[str, list[str]]:
    text = "\n".join(strings)
    groups = {
        "urls": URL_RE.findall(text),
        "emails": EMAIL_RE.findall(text),
        "ips": IPV4_RE.findall(text),
        "domains": DOMAIN_RE.findall(text),
        "hashes": HASH_RE.findall(text),
    }
    return {key: list(dict.fromkeys(value))[:100] for key, value in groups.items()}


def _pdf_metadata(data: bytes) -> dict[str, Any]:
    metadata = {
        key.decode(): value.decode("latin-1", "replace")
        for key, value in PDF_META_RE.findall(data[:2_000_000])
    }
    return {
        "metadata": metadata,
        "javascript": b"/JavaScript" in data or b"/JS" in data,
        "embedded_files": b"/EmbeddedFile" in data,
        "open_action": b"/OpenAction" in data,
    }


def _zip_metadata(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"files": [], "metadata": {}, "macros": False, "external_links": False}
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            info["files"] = names[:200]
            info["macros"] = any(name.lower().endswith("vbaproject.bin") for name in names)
            info["external_links"] = any(
                "externalLink" in name or "externalLink" in archive.read(name).decode("utf-8", "ignore")
                for name in names
                if name.lower().endswith((".rels", ".xml"))
            )
            for name in ("docProps/core.xml", "docProps/app.xml"):
                if name in names:
                    info["metadata"][name] = archive.read(name).decode("utf-8", "replace")[:3000]
    except (zipfile.BadZipFile, OSError, KeyError):
        pass
    return info


def _pe_metadata(data: bytes) -> dict[str, Any]:
    result: dict[str, Any] = {"is_pe": False}
    if not data.startswith(b"MZ") or len(data) < 64:
        return result
    offset = struct.unpack_from("<I", data, 0x3C)[0]
    if offset + 24 > len(data) or data[offset:offset + 4] != b"PE\0\0":
        return result
    machine, sections, timestamp = struct.unpack_from("<HHI", data, offset + 4)
    result.update(
        {
            "is_pe": True,
            "machine": hex(machine),
            "sections_count": sections,
            "timestamp": timestamp,
            "sections": [],
        }
    )
    section_offset = offset + 24 + struct.unpack_from("<H", data, offset + 20)[0]
    for index in range(min(sections, 20)):
        start = section_offset + index * 40
        if start + 40 > len(data):
            break
        name = data[start:start + 8].rstrip(b"\0").decode("latin-1", "replace")
        raw_size = struct.unpack_from("<I", data, start + 16)[0]
        raw_ptr = struct.unpack_from("<I", data, start + 20)[0]
        chunk = data[raw_ptr:raw_ptr + raw_size] if raw_ptr < len(data) else b""
        result["sections"].append(
            {"name": name, "raw_size": raw_size, "entropy": _entropy(chunk[:200_000])}
        )
    return result


def _exif(data: bytes) -> dict[str, Any]:
    """Lector EXIF mínimo para JPEG/TIFF, sin Pillow."""
    if not data.startswith(b"\xff\xd8"):
        return {}
    pos = 2
    exif = b""
    while pos + 4 < len(data):
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9):
            pos += 2
            continue
        length = struct.unpack_from(">H", data, pos + 2)[0]
        if marker == 0xE1 and data[pos + 4:pos + 10] == b"Exif\0\0":
            exif = data[pos + 10:pos + 2 + length]
            break
        pos += 2 + length
    if not exif or len(exif) < 8:
        return {}
    endian = "<" if exif[:2] == b"II" else ">"
    try:
        ifd0 = struct.unpack_from(endian + "I", exif, 4)[0]
    except struct.error:
        return {}

    tags = {0x010F: "make", 0x0110: "model", 0x0132: "datetime", 0x8769: "exif_ifd", 0x8825: "gps_ifd"}
    found: dict[str, Any] = {}

    def read_ifd(offset: int, wanted: dict[int, str]) -> None:
        if offset + 2 > len(exif):
            return
        count = struct.unpack_from(endian + "H", exif, offset)[0]
        for index in range(min(count, 64)):
            entry = offset + 2 + index * 12
            if entry + 12 > len(exif):
                break
            tag, typ, amount = struct.unpack_from(endian + "HHI", exif, entry)
            if tag not in wanted:
                continue
            value_offset = entry + 8
            if typ == 2:  # ASCII
                size = amount
                start = value_offset if size <= 4 else struct.unpack_from(endian + "I", exif, value_offset)[0]
                raw = exif[start:start + size].split(b"\0", 1)[0]
                found[wanted[tag]] = raw.decode("latin-1", "replace")
            elif typ in (3, 4) and amount == 1:
                fmt = "H" if typ == 3 else "I"
                found[wanted[tag]] = struct.unpack_from(endian + fmt, exif, value_offset)[0]

    read_ifd(ifd0, tags)
    if ifd0 + 2 <= len(exif):
        count = struct.unpack_from(endian + "H", exif, ifd0)[0]
        gps_offset = None
        for index in range(min(count, 64)):
            entry = ifd0 + 2 + index * 12
            if entry + 12 <= len(exif):
                tag, _typ, _amount = struct.unpack_from(endian + "HHI", exif, entry)
                if tag == 0x8825:
                    gps_offset = struct.unpack_from(endian + "I", exif, entry + 8)[0]
        if gps_offset:
            gps_tags = {1: "gps_latitude_ref", 2: "gps_latitude", 3: "gps_longitude_ref", 4: "gps_longitude"}
            read_ifd(gps_offset, gps_tags)
    return found


def _detect_type(data: bytes, path: Path) -> str:
    if data.startswith(b"MZ"):
        return "pe"
    if data.startswith(b"\x7fELF"):
        return "elf"
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "zip"
    if data.startswith(b"\xd4\xc3\xb2\xa1") or data.startswith(b"\xa1\xb2\xc3\xd4"):
        return "pcap"
    if data.startswith(b"\x0a\x0d\x0d\x0a"):
        return "pcapng"
    if data.startswith(b"\xca\xfe\xba\xbe"):
        return "macho"
    return path.suffix.lower().lstrip(".") or "binary"


def analyze_file(path: str) -> dict[str, Any]:
    file_path = Path(path)
    data = file_path.read_bytes()
    strings = _strings(data)
    file_type = _detect_type(data, file_path)
    result: dict[str, Any] = {
        "path": str(file_path),
        "name": file_path.name,
        "size": len(data),
        "type": file_type,
        "hashes": {
            "md5": hashlib.md5(data).hexdigest(),
            "sha1": hashlib.sha1(data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
        "entropy": _entropy(data),
        "strings": strings[:80],
        "iocs": _iocs(strings),
        "suspicious_strings": [value for value in strings if any(term in value.lower() for term in SUSPICIOUS_STRINGS)][:30],
    }
    if file_type == "pdf":
        result["pdf"] = _pdf_metadata(data)
    if file_type == "zip":
        result["zip"] = _zip_metadata(file_path)
    if file_type == "pe":
        result["pe"] = _pe_metadata(data)
    if file_type in ("jpeg", "tiff"):
        result["exif"] = _exif(data)
    flags = []
    if result["suspicious_strings"]:
        flags.append("strings sospechosos")
    if result.get("pdf", {}).get("javascript"):
        flags.append("PDF con JavaScript")
    if result.get("pdf", {}).get("embedded_files"):
        flags.append("PDF con archivos embebidos")
    if result.get("zip", {}).get("macros"):
        flags.append("documento con macros")
    if result.get("zip", {}).get("external_links"):
        flags.append("enlaces externos")
    if file_type in ("pe", "elf", "macho"):
        flags.append("binario ejecutable")
    if result["entropy"] > 7.4:
        flags.append("entropía alta: posible cifrado/packing")
    result["flags"] = flags
    result["risk"] = "alto" if len(flags) >= 3 else "medio" if flags else "bajo"
    return result
