"""Validación local de direcciones Bitcoin y Ethereum, sin APIs externas."""

from __future__ import annotations

import hashlib
import re

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
ETH_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def _base58_decode(value: str) -> bytes:
    number = 0
    for char in value:
        if char not in BASE58_ALPHABET:
            raise ValueError("Caracter Base58 inválido.")
        number = number * 58 + BASE58_ALPHABET.index(char)
    raw = number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b""
    pad = len(value) - len(value.lstrip("1"))
    return b"\0" * pad + raw


def _bech32_polymod(values: list[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    checksum = 1
    for value in values:
        top = checksum >> 25
        checksum = ((checksum & 0x1FFFFFF) << 5) ^ value
        for index in range(5):
            if (top >> index) & 1:
                checksum ^= generators[index]
    return checksum


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(char) >> 5 for char in hrp] + [0] + [ord(char) & 31 for char in hrp]


def _bech32_verify(hrp: str, data: list[int]) -> bool:
    return _bech32_polymod(_bech32_hrp_expand(hrp) + data) in (1, 0x2BC830A3)


def _convertbits(data: list[int], from_bits: int, to_bits: int, pad: bool) -> bytes:
    acc = 0
    bits = 0
    result = bytearray()
    max_value = (1 << to_bits) - 1
    for value in data:
        if value < 0 or value >> from_bits:
            raise ValueError("Valor Bech32 fuera de rango.")
        acc = (acc << from_bits) | value
        bits += from_bits
        while bits >= to_bits:
            bits -= to_bits
            result.append((acc >> bits) & max_value)
    if pad:
        if bits:
            result.append((acc << (to_bits - bits)) & max_value)
    elif bits >= from_bits or ((acc << (to_bits - bits)) & max_value):
        raise ValueError("Relleno Bech32 inválido.")
    return bytes(result)


def _bech32_decode(value: str) -> tuple[str, list[int]]:
    if any(ord(char) < 33 or ord(char) > 126 for char in value):
        raise ValueError("Bech32 contiene caracteres inválidos.")
    lowered = value.lower()
    if value != lowered and value != value.upper():
        raise ValueError("Bech32 no puede mezclar mayúsculas y minúsculas.")
    position = lowered.rfind("1")
    if position < 1 or position + 7 > len(lowered):
        raise ValueError("Separador Bech32 inválido.")
    hrp = lowered[:position]
    try:
        data = [BECH32_CHARSET.index(char) for char in lowered[position + 1:]]
    except ValueError as exc:
        raise ValueError("Caracter Bech32 inválido.") from exc
    if not _bech32_verify(hrp, data):
        raise ValueError("Checksum Bech32 inválido.")
    return hrp, data[:-6]


def analyze_crypto(address: str) -> dict:
    """Clasifica y valida una dirección; no consulta balances ni transacciones."""
    address = str(address or "").strip()
    result = {
        "address": address,
        "valid": False,
        "format": "desconocido",
        "network": "desconocido",
        "checksum": "no verificado",
        "warning": "Sin consulta de blockchain: solo validación local.",
    }
    if ETH_RE.match(address):
        result.update(
            {
                "valid": True,
                "format": "ethereum",
                "network": "ethereum",
                "checksum": "formato válido (EIP-55 no verificado)",
            }
        )
        return result
    if address.lower().startswith(("bc1", "tb1")):
        try:
            hrp, payload = _bech32_decode(address)
            if not payload:
                raise ValueError("Sin programa witness.")
            version = payload[0]
            result.update(
                {
                    "valid": True,
                    "format": "bech32/bech32m",
                    "network": "bitcoin" if hrp == "bc" else "testnet",
                    "checksum": "válido",
                    "witness_version": version,
                    "witness_program_hex": _convertbits(payload[1:], 5, 8, False).hex(),
                }
            )
        except ValueError as exc:
            result["error"] = str(exc)
        return result
    if address[:1] in ("1", "3"):
        try:
            decoded = _base58_decode(address)
            if len(decoded) != 25:
                raise ValueError("Longitud Base58Check inválida.")
            payload, checksum = decoded[:-4], decoded[-4:]
            expected = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
            if checksum != expected:
                raise ValueError("Checksum Base58Check inválido.")
            result.update(
                {
                    "valid": True,
                    "format": "base58check",
                    "network": "bitcoin" if payload[0] == 0 else "bitcoin-p2sh",
                    "checksum": "válido",
                    "version_byte": payload[0],
                }
            )
        except ValueError as exc:
            result["error"] = str(exc)
        return result
    result["error"] = "Formato no reconocido."
    return result
