#!/usr/bin/env python3
"""Verificación real de todos los módulos contra fuentes públicas.

Uso:
    python scripts/live_check.py

Requiere red. No forma parte de las pruebas unitarias. Sale con código 1 si una
comprobación esperada falla.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass

from app.core.config import Settings  # noqa: E402
from app.database.repository import Repository  # noqa: E402
from app.engine.engine import InvestigationEngine  # noqa: E402


class CheckFailure(AssertionError):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


def main() -> int:
    import app.modules  # noqa: F401
    from app.engine.registry import DEFAULT_REGISTRY

    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings(
            data_dir=Path(tmp),
            db_path=Path(tmp) / "live.db",
            module_timeout=90,
            http_timeout=20,
            max_response_bytes=2_000_000,
            rate_limit_per_second=8,
            log_level="WARNING",
            github_token=os.environ.get("GITHUB_TOKEN", ""),
        )
        settings.ensure_directories()
        repo = Repository(settings.db_path)
        repo.initialize()
        engine = InvestigationEngine(DEFAULT_REGISTRY, repo, settings)

        cases = []

        def case(label, target, module, verifier, target_type=None, options=None):
            cases.append((label, target, module, verifier, target_type, options))

        def dns(data):
            require(data.get("records", {}).get("A"), "sin A")
            require(data.get("records", {}).get("NS"), "sin NS")
            require(
                any(isinstance(item.get("ttl"), int) for item in data["records"]["A"]),
                "sin TTL entero",
            )

        def rdap(data):
            require(
                "Assigned Numbers Authority" in (data.get("registrar") or ""),
                "registrador de IANA ausente",
            )
            require(data.get("nameservers"), "sin nameservers")
            require("registration" in data.get("events", {}), "evento registration ausente")
            require(data.get("dnssec") is True, "DNSSEC no detectado")

        def subdomains(data):
            hosts = {item["host"] for item in data.get("hosts", [])}
            require(data.get("total", 0) > 0, "sin subdominios")
            require(bool(hosts & {"www.iana.org", "data.iana.org"}), f"hosts inesperados: {hosts}")

        def tls(data):
            require(data.get("verified") is True, "certificado no verificado")
            require(len(data.get("sha256") or "") == 64, "fingerprint inválido")
            require(str(data.get("tls_version", "")).startswith("TLSv1"), "versión TLS inesperada")
            require("github.com" in (data.get("san") or []), "SAN github.com ausente")
            require((data.get("days_left") or 0) > 0, "certificado vencido")

        def http(data):
            require(data.get("status") == 200, "HTTP distinto de 200")
            require("github" in (data.get("title") or "").lower(), "título de GitHub ausente")
            require(data.get("https") is True, "no quedó en HTTPS")
            require(isinstance(data.get("security_score"), int), "score ausente")

        def wayback(data):
            require(data.get("total", 0) > 0, "sin capturas")
            require(data.get("first") and data.get("last"), "sin primera/última")
            require("web.archive.org" in data["last"]["snapshot"], "enlace de archivo inválido")

        def ip_intel(data):
            item = (data.get("ips") or [{}])[0]
            require(item.get("geo", {}).get("countryCode") == "US", "país inesperado")
            require("15169" in (item.get("geo", {}).get("as") or ""), "ASN de Google ausente")
            require(any("dns.google" in ptr for ptr in item.get("ptr", [])), "PTR dns.google ausente")

        def email(data):
            require(any("google.com" in mx["host"] for mx in data.get("mx", [])), "MX de Google ausente")
            require("_spf.google.com" in (data.get("spf", {}).get("record") or ""), "SPF de Google ausente")
            require(data.get("dmarc", {}).get("found") is True, "DMARC ausente")

        def host_intel(data):
            item = (data.get("ips") or [{}])[0]
            require(data.get("passive") is True, "modo pasivo ausente")
            require(item.get("geo", {}).get("countryCode") == "US", "país inesperado")
            require("15169" in (item.get("geo", {}).get("as") or ""), "ASN de Google ausente")
            require(53 in (item.get("shodan", {}).get("ports") or []), "puerto 53 de Shodan ausente")

        def typosquat(data):
            require(data.get("generated", 0) > 0, "sin permutaciones")
            require(data.get("resolved", 0) > 0, "ninguna permutación resuelve")
            require(data.get("notes"), "sin notas defensivas")
            require(any("no se envían formularios" in note.lower() for note in data["notes"]), "nota defensiva ausente")

        def username(data):
            git = next((item for item in data.get("results", []) if item["site"] == "GitHub"), None)
            require(git is not None, "GitHub no consultado")
            require(git["state"] == "found", "GitHub no encontrado")
            require(data.get("checked", 0) >= 50, "menos de 50 sitios")

        def github_user(data):
            require(data.get("mode") == "user", "modo user ausente")
            require(data.get("profile", {}).get("login") == "torvalds", "login inesperado")
            require((data.get("stats", {}).get("followers") or 0) > 1000, "followers inesperados")

        def github_repo(data):
            require(data.get("mode") == "repo", "modo repo ausente")
            require((data.get("stats", {}).get("stars") or 0) > 1000, "stars inesperadas")
            require((data.get("stats", {}).get("forks") or 0) > 1000, "forks inesperados")
            require(data.get("forks", {}).get("items"), "sin forks listados")

        def toolbox(data):
            require(data.get("output") == "hxxps://example[.]com/a[@]b[.]com", "defang incorrecto")

        def dorks(data):
            require(data.get("kind") == "domain", "tipo de dorks inesperado")
            require(any("site:example.com" in item["query"] for item in data.get("dorks", [])), "dork site: ausente")

        case("DNS", "example.com", "dns", dns)
        case("RDAP", "example.com", "rdap", rdap)
        case("Subdominios", "iana.org", "subdomains", subdomains)
        case("TLS", "github.com", "tls", tls)
        case("HTTP", "https://github.com/", "http", http)
        case("Wayback", "example.com", "wayback", wayback)
        case("IP Intel", "8.8.8.8", "ip_intel", ip_intel)
        case("Host Intel", "8.8.8.8", "host_intel", host_intel)
        case("Typosquat", "example.com", "typosquat", typosquat, "domain", {"http": False})
        case("Email", "test@example.com", "email", email)
        case("Username", "torvalds", "username", username)
        case("GitHub user", "torvalds", "github", github_user)
        case("GitHub repo", "torvalds/linux", "github", github_repo)
        case("Toolbox", "https://example.com/a@b.com", "toolbox", toolbox, "text", {"action": "defang", "input": "https://example.com/a@b.com"})
        case("Dorks", "example.com", "dorks", dorks)

        failures = 0
        skipped = 0
        print(f"{'MÓDULO':<14} {'ESTADO':<10} {'TIEMPO':>8}  COMPROBACIÓN")
        print("-" * 78)
        for label, target, module, verifier, target_type, options in cases:
            started = time.monotonic()
            try:
                result = engine.run_sync(
                    target,
                    modules=[module],
                    target_type=target_type,
                    options=options or {},
                )
                item = result["modules"][0]
                if item["status"] not in ("ok", "partial"):
                    codes = {error.get("code") for error in item.get("errors") or []}
                    if "rate_limited" in codes:
                        skipped += 1
                        elapsed = time.monotonic() - started
                        print(f"{label:<14} {'SKIP':<10} {elapsed:>7.1f}s  límite externo de GitHub")
                        continue
                    raise CheckFailure(
                        f"{item['status']}: {item.get('errors') or 'sin detalle'}"
                    )
                verifier(item.get("data") or {})
                elapsed = time.monotonic() - started
                print(f"{label:<14} {item['status']:<10} {elapsed:>7.1f}s  OK")
            except CheckFailure as exc:
                failures += 1
                elapsed = time.monotonic() - started
                print(f"{label:<14} {'FAIL':<10} {elapsed:>7.1f}s  {exc}")
            except Exception as exc:  # noqa: BLE001
                failures += 1
                elapsed = time.monotonic() - started
                print(f"{label:<14} {'ERROR':<10} {elapsed:>7.1f}s  {type(exc).__name__}: {exc}")

        print("-" * 78)
        print(
            f"{len(cases) - failures - skipped}/{len(cases)} comprobaciones OK"
            + (f" · {skipped} omitidas por límite externo" if skipped else "")
        )
        return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
