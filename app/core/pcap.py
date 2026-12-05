"""Parser PCAP local mínimo: Ethernet, IPv4, TCP/UDP, DNS, HTTP y TLS SNI."""

from __future__ import annotations

import struct
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_PACKETS = 5000


def _dns_name(data: bytes, offset: int, depth: int = 0) -> tuple[str, int]:
    if depth > 8 or offset >= len(data):
        return "", offset
    labels = []
    while offset < len(data):
        length = data[offset]
        offset += 1
        if length == 0:
            break
        if length & 0xC0:
            if offset >= len(data):
                break
            pointer = ((length & 0x3F) << 8) | data[offset]
            name, _ = _dns_name(data, pointer, depth + 1)
            if name:
                labels.append(name)
            offset += 1
            break
        chunk = data[offset:offset + length]
        labels.append(chunk.decode("latin-1", "replace"))
        offset += length
    return ".".join(labels), offset


def _dns_payload(payload: bytes) -> list[str]:
    if len(payload) < 12:
        return []
    qdcount = struct.unpack_from(">H", payload, 4)[0]
    offset = 12
    names = []
    for _ in range(min(qdcount, 20)):
        name, offset = _dns_name(payload, offset)
        if name:
            names.append(name)
        offset += 4
        if offset >= len(payload):
            break
    return names


def _tls_sni(payload: bytes) -> str:
    if len(payload) < 6 or payload[0] != 0x16:
        return ""
    try:
        offset = 5
        if payload[offset] != 0x01:
            return ""
        offset += 4 + 2 + 32
        session_len = payload[offset]
        offset += 1 + session_len
        cipher_len = struct.unpack_from(">H", payload, offset)[0]
        offset += 2 + cipher_len
        compression_len = payload[offset]
        offset += 1 + compression_len
        ext_len = struct.unpack_from(">H", payload, offset)[0]
        offset += 2
        end = min(len(payload), offset + ext_len)
        while offset + 4 <= end:
            ext_type, ext_size = struct.unpack_from(">HH", payload, offset)
            offset += 4
            if ext_type == 0 and offset + 5 <= len(payload):
                list_len = struct.unpack_from(">H", payload, offset)[0]
                pos = offset + 2
                if pos + 3 <= len(payload):
                    name_type = payload[pos]
                    name_len = struct.unpack_from(">H", payload, pos + 1)[0]
                    if name_type == 0:
                        return payload[pos + 3:pos + 3 + name_len].decode("latin-1", "replace")
                _ = list_len
            offset += ext_size
    except (IndexError, struct.error):
        return ""
    return ""


def _http_payload(payload: bytes) -> dict[str, str] | None:
    if not payload:
        return None
    first = payload.split(b"\r\n", 1)[0].decode("latin-1", "replace")
    if not first.startswith(("GET ", "POST ", "HEAD ", "PUT ", "DELETE ", "OPTIONS ")):
        return None
    headers = {}
    for line in payload.split(b"\r\n")[1:40]:
        if b":" not in line:
            continue
        key, value = line.split(b":", 1)
        headers[key.decode("latin-1", "replace").lower()] = value.decode("latin-1", "replace").strip()
    return {
        "request": first[:300],
        "host": headers.get("host", ""),
        "user_agent": headers.get("user-agent", ""),
    }


def _ip_packet(packet: bytes) -> tuple[int, int, int, bytes, str, str] | None:
    offset = 14
    if len(packet) < offset + 20:
        return None
    ether_type = struct.unpack_from(">H", packet, 12)[0]
    if ether_type == 0x8100 and len(packet) >= offset + 4:
        ether_type = struct.unpack_from(">H", packet, offset + 2)[0]
        offset += 4
    if ether_type != 0x0800:
        return None
    version_ihl = packet[offset]
    if version_ihl >> 4 != 4:
        return None
    ihl = (version_ihl & 0x0F) * 4
    proto = packet[offset + 9]
    src = ".".join(str(byte) for byte in packet[offset + 12:offset + 16])
    dst = ".".join(str(byte) for byte in packet[offset + 16:offset + 20])
    transport = packet[offset + ihl:]
    if len(transport) < 4:
        return None
    sport, dport = struct.unpack_from(">HH", transport, 0)
    if proto == 6 and len(transport) >= 20:
        tcp_offset = (transport[12] >> 4) * 4
        payload = transport[tcp_offset:]
    elif proto == 17:
        payload = transport[8:]
    else:
        payload = b""
    return proto, sport, dport, payload, src, dst


def _format_ts(seconds: float) -> str:
    try:
        return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return ""


def analyze_pcap(path: str) -> dict[str, Any]:
    data = Path(path).read_bytes()
    if data.startswith(b"\x0a\x0d\x0d\x0a"):
        raise ValueError("PCAPng todavía no está soportado; convertí a .pcap clásico.")
    if len(data) < 24:
        raise ValueError("PCAP demasiado corto.")
    magic = data[:4]
    if magic == b"\xd4\xc3\xb2\xa1":
        endian = "<"
    elif magic == b"\xa1\xb2\xc3\xd4":
        endian = ">"
    else:
        raise ValueError("Firma PCAP inválida.")
    linktype = struct.unpack_from(endian + "I", data, 20)[0]
    offset = 24
    packets = 0
    total_bytes = 0
    first_ts = None
    last_ts = None
    protocols = Counter()
    src_counter = Counter()
    dst_counter = Counter()
    port_counter = Counter()
    dns_queries: list[str] = []
    http_requests: list[dict[str, str]] = []
    tls_sni: list[str] = []
    events: list[dict[str, Any]] = []
    truncated = False
    while offset + 16 <= len(data):
        if packets >= MAX_PACKETS:
            truncated = True
            break
        ts_sec, ts_usec, incl_len, _orig = struct.unpack_from(endian + "IIII", data, offset)
        offset += 16
        if incl_len > len(data) - offset:
            break
        packet = data[offset:offset + incl_len]
        offset += incl_len
        packets += 1
        total_bytes += incl_len
        timestamp = ts_sec + ts_usec / 1_000_000
        first_ts = timestamp if first_ts is None else first_ts
        last_ts = timestamp if last_ts is None else last_ts
        if linktype != 1:
            continue
        parsed = _ip_packet(packet)
        if not parsed:
            continue
        proto, sport, dport, payload, src, dst = parsed
        protocols["tcp" if proto == 6 else "udp" if proto == 17 else str(proto)] += 1
        port_counter[sport] += 1
        port_counter[dport] += 1
        src_counter[src] += 1
        dst_counter[dst] += 1
        if 53 in (sport, dport) and payload:
            for name in _dns_payload(payload):
                dns_queries.append(name)
                if len(events) < 100:
                    events.append({"at": _format_ts(timestamp), "kind": "dns", "detail": name})
        if 80 in (sport, dport) or 8080 in (sport, dport):
            request = _http_payload(payload)
            if request:
                http_requests.append(request)
                if len(events) < 100:
                    events.append({"at": _format_ts(timestamp), "kind": "http", "detail": f"{request['request']} {request['host']}"})
        if 443 in (sport, dport):
            sni = _tls_sni(payload)
            if sni:
                tls_sni.append(sni)
                if len(events) < 100:
                    events.append({"at": _format_ts(timestamp), "kind": "tls", "detail": sni})
    def uniq(values, limit=100):
        return list(dict.fromkeys(values))[:limit]
    return {
        "path": str(Path(path)),
        "packets": packets,
        "bytes": total_bytes,
        "truncated": truncated,
        "first_seen": _format_ts(first_ts) if first_ts else "",
        "last_seen": _format_ts(last_ts) if last_ts else "",
        "protocols": dict(protocols),
        "top_sources": src_counter.most_common(20),
        "top_destinations": dst_counter.most_common(20),
        "top_ports": port_counter.most_common(20),
        "dns_queries": uniq(dns_queries),
        "http_requests": http_requests[:100],
        "tls_sni": uniq(tls_sni),
        "events": events[:100],
    }
