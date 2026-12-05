"""Genera un PCAP de demostración seguro para PCAP Intelligence.

No contiene malware, credenciales reales ni tráfico de terceros. Usa dominios
reservados (example.com/example.net/example.org) y rangos de documentación
(RFC 5737). El objetivo es que el analizador muestre DNS, HTTP de login, TLS
SNI, talkers, puertos y eventos.
"""

from __future__ import annotations

import ipaddress
import struct
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
START = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc).timestamp()


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def ipv4(src: str, dst: str, proto: int, payload: bytes, ident: int) -> bytes:
    total = 20 + len(payload)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        total,
        ident,
        0x4000,
        64,
        proto,
        0,
        ipaddress.ip_address(src).packed,
        ipaddress.ip_address(dst).packed,
    )
    header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    return header + payload


def tcp(src: str, dst: str, sport: int, dport: int, seq: int, ack: int, flags: int, payload: bytes, ident: int) -> bytes:
    offset_flags = (5 << 12) | flags
    header = struct.pack(
        "!HHIIHHHH",
        sport,
        dport,
        seq,
        ack,
        offset_flags,
        64240,
        0,
        0,
    )
    pseudo = (
        ipaddress.ip_address(src).packed
        + ipaddress.ip_address(dst).packed
        + struct.pack("!BBH", 0, 6, len(header) + len(payload))
    )
    header = header[:16] + struct.pack("!H", checksum(pseudo + header + payload)) + header[18:]
    return ipv4(src, dst, 6, header + payload, ident)


def udp(src: str, dst: str, sport: int, dport: int, payload: bytes) -> bytes:
    header = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0)
    pseudo = (
        ipaddress.ip_address(src).packed
        + ipaddress.ip_address(dst).packed
        + struct.pack("!BBH", 0, 17, len(header) + len(payload))
    )
    header = header[:6] + struct.pack("!H", checksum(pseudo + header + payload))
    return ipv4(src, dst, 17, header + payload, 0x1000 + dport)


def dns_query(name: str, qtype: int = 1, *, response_ip: str | None = None, txid: int = 0x1234) -> bytes:
    question = b"".join(bytes([len(part)]) + part.encode("ascii") for part in name.split(".")) + b"\x00"
    question += struct.pack("!HH", qtype, 1)
    if response_ip is None:
        return struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0) + question
    answer = b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 300, 4) + ipaddress.ip_address(response_ip).packed
    return struct.pack("!HHHHHH", txid, 0x8180, 1, 1, 0, 0) + question + answer


def tls_client_hello(sni: str) -> bytes:
    name = sni.encode("ascii")
    sni_entry = b"\x00" + struct.pack("!H", len(name)) + name
    sni_list = struct.pack("!H", len(sni_entry)) + sni_entry
    extension = b"\x00\x00" + struct.pack("!H", len(sni_list)) + sni_list
    extensions = struct.pack("!H", len(extension)) + extension

    client = (
        b"\x03\x03"
        + bytes(range(32))
        + b"\x00"
        + b"\x00\x04\x13\x01\x13\x02"
        + b"\x01\x00"
        + extensions
    )
    handshake = b"\x01" + len(client).to_bytes(3, "big") + client
    return b"\x16\x03\x01" + len(handshake).to_bytes(2, "big") + handshake


def http_request(method: str, path: str, host: str, body: str = "", user_agent: str = "Mozilla/5.0 DocketDemo/1.0") -> bytes:
    payload = body.encode("utf-8")
    lines = [
        f"{method} {path} HTTP/1.1",
        f"Host: {host}",
        f"User-Agent: {user_agent}",
        "Accept: text/html,application/json",
    ]
    if payload:
        lines.extend(["Content-Type: application/x-www-form-urlencoded", f"Content-Length: {len(payload)}"])
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii") + payload


def ethernet(payload: bytes) -> bytes:
    return b"\x00\x11\x22\x33\x44\x55" + b"\x66\x77\x88\x99\xaa\xbb" + b"\x08\x00" + payload


def build() -> list[bytes]:
    packets: list[bytes] = []
    client = "192.0.2.10"
    other_client = "198.51.100.23"
    dns_server = "192.0.2.53"
    web = "192.0.2.80"
    web2 = "192.0.2.81"
    api = "203.0.113.40"

    # DNS: login, API, mail and a phishing-style lookalike.
    dns_cases = [
        (client, "login.example.com", 1, web),
        (client, "secure.example.com", 1, web2),
        (other_client, "api.example.net", 1, api),
        (other_client, "mail.example.com", 15, None),
        (client, "phish-login.example.org", 1, "198.51.100.99"),
    ]
    for index, (src, name, qtype, answer) in enumerate(dns_cases):
        txid = 0x2000 + index
        query = dns_query(name, qtype, txid=txid)
        packets.append(ethernet(udp(src, dns_server, 53000 + index, 53, query)))
        if answer:
            response = dns_query(name, qtype, response_ip=answer, txid=txid)
            packets.append(ethernet(udp(dns_server, src, 53, 53000 + index, response)))

    # TCP handshakes to make talkers/ports look realistic.
    packets.append(ethernet(tcp(client, web, 49152, 80, 1000, 0, 0x02, b"", 1)))
    packets.append(ethernet(tcp(web, client, 80, 49152, 5000, 1001, 0x12, b"", 2)))
    packets.append(ethernet(tcp(client, web2, 49153, 443, 1002, 0, 0x02, b"", 3)))

    # Login attempts over HTTP and a non-standard API port.
    packets.append(ethernet(tcp(
        client, web, 49154, 80, 2000, 1, 0x18,
        http_request("POST", "/login", "login.example.com", "username=demo&password=not-a-real-password"),
        10,
    )))
    packets.append(ethernet(tcp(
        other_client, web2, 49155, 80, 2100, 1, 0x18,
        http_request("POST", "/admin/login", "admin.example.com", "user=test&pass=invalid"),
        11,
    )))
    packets.append(ethernet(tcp(
        client, api, 49156, 8080, 2200, 1, 0x18,
        http_request("POST", "/api/auth/login", "api.example.net", '{"username":"demo","password":"nope"}'),
        12,
    )))
    packets.append(ethernet(tcp(
        other_client, web, 49157, 80, 2300, 1, 0x18,
        http_request("GET", "/wp-login.php", "blog.example.com"),
        13,
    )))

    # TLS ClientHello with SNI, as a browser would send before login.
    packets.append(ethernet(tcp(
        client, web2, 49158, 443, 2400, 1, 0x18,
        tls_client_hello("secure.example.com"),
        14,
    )))
    packets.append(ethernet(tcp(
        other_client, web2, 49159, 443, 2500, 1, 0x18,
        tls_client_hello("login.example.org"),
        15,
    )))

    # A few extra DNS lookups and a telemetry-style destination.
    packets.append(ethernet(udp(other_client, dns_server, 53010, 53, dns_query("cdn.example.net", 1, response_ip="203.0.113.50", txid=0x3001))))
    packets.append(ethernet(udp(client, dns_server, 53011, 53, dns_query("status.example.org", 1, response_ip="203.0.113.51", txid=0x3002))))
    packets.append(ethernet(tcp(other_client, "203.0.113.60", 49160, 22, 3000, 1, 0x18, b"SSH-2.0-demo\r\n", 16)))
    return packets


def main() -> None:
    packets = build()
    out = ROOT / "login-demo.pcap"
    with out.open("wb") as handle:
        handle.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for index, packet in enumerate(packets):
            timestamp = START + index * 0.25
            seconds = int(timestamp)
            micros = int((timestamp - seconds) * 1_000_000)
            handle.write(struct.pack("<IIII", seconds, micros, len(packet), len(packet)))
            handle.write(packet)
    print(out)


if __name__ == "__main__":
    main()
