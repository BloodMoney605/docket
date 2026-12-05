[English](TEST_REPORT.en.md) · [Español](TEST_REPORT.md)

# Test report — Docket 2.0.0

Date: 2026-11-29. Main environment: Windows 11, Python 3.14.3, Chrome, Docker
29.9.2, PyInstaller 6.22.3.

## Summary

| Area | Result |
|---|---|
| Offline suite | **242 tests OK**, 4 skipped (live) |
| Live module tests | **4/4 OK** |
| MCP server tests | **15/15 OK** |
| Smoke test of the 23 MCP tools | **smoke subset OK** |
| HTTP API end to end | **19/19 checks** |
| Spanish/English UI | **OK** (toggle and string audit) |
| Dark Web / Crypto state | **OK** (Dark Web not usable; Crypto marked unstable) |
| Docker | **OK** (build, health 200, dashboard 200) |
| `Docket.exe` | **OK** (11.7 MB, `--version`, dashboard 200) |
| Wheel in a clean venv | **OK** (dashboard + MCP) |
| Local documentation links | **0 broken** across 30 files |
| Secret and path scan | **OK** |

## Offline suite

```bash
python -m unittest discover -s tests/unit -t .
python scripts/check.py
```

Result: 242 tests OK, 4 skipped because they are network tests that require
`DOCKET_INTEGRATION=1`. `scripts/check.py` also validates compilation and the
absence of secrets/personal paths.

Functional coverage: engine, concurrency, cancellation, timeouts, SSRF, SQLite
database, API/SSE, exporters, parsers for the 21 registered modules, configuration, history
and the MCP server.

## Live tests

```bash
DOCKET_INTEGRATION=1 python -m unittest tests.unit -v
```

RDAP, TLS, HTTP and IP intelligence against real services: **4/4 OK**.

## MCP server

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

- 23 tools listed by the protocol.
- stdio handshake in English and Spanish (`--lang es`).
- Descriptions and instructions in the selected language.
- Target validation, incompatible targets, unknown module, timeouts and module
  errors.
- `investigate` fast/full, concurrency and error status when every module fails.
- stdio, SSE and streamable HTTP transports tested.

Real smoke test of the 23 tools: **smoke subset OK**. Observed timings:

| Tool | Approximate time |
|---|---|
| `dns_lookup` | 1.8 s |
| `whois_lookup` | 0.7 s |
| `tls_certificate` | 0.1 s |
| `http_headers` | 0.8 s |
| `wayback_history` | 10–25 s |
| `ip_intelligence` | 0.8–1.1 s |
| `host_intelligence` | 2–2.7 s |
| `email_security` | 4.8 s |
| `github_lookup` | 2.3 s |
| `typosquatting_scan` | 19.6 s (DNS only) |
| `subdomain_scan` | 43–57 s (90 hosts) |
| `username_search` | 4.7 s (48 sites) |
| `investigate` fast | 2.9–3.2 s (4 modules) |
| `investigate` full | 22.5 s (8 modules) |

Installing the wheel in a clean venv outside the repository was also tested with
`docket-mcp`: 23 tools and real calls OK.

## HTTP API

End-to-end test against a real server: health, config, modules, domain/email
detection, investigation creation, polling, JSON/Markdown/CSV export, printable
view, history, filters, cancellation and deletion. **19/19 checks OK.**

## Bilingual UI

- Spanish by default; the sidebar button switches to English and back, with
  persistence in `localStorage`.
- 548 visible strings were audited across home, modules, history, settings,
  results and Countries. The only strings still in Spanish are source data
  (country names, agency descriptions) and proper names, plus technical module
  messages shown as evidence.
- Dates and numbers change format with the language.
- Screenshots: `docs/assets/docket-home-en.png`, `docket-graph-en.png`,
  `docket-phone-en.png`.

## Docker

```bash
docker build -t docket-osint:test .
docker run --rm -d --name Docket-test -p 127.0.0.1:8798:8765 docket-osint:test
```

`/api/health` returned 200 and the dashboard served the HTML with `i18n.js`. The
container listens on `0.0.0.0` only inside the isolated network; the port is
published on the host's `127.0.0.1`.

## Windows executable

PyInstaller generated `ejecutable/Docket.exe` (11.7 MB) without the MCP
dependencies. `--version` returns `Docket 2.0.0`; the dashboard responds 200 and
serves `i18n.js`.

## Wheel

`DOCKET_osint-2.0.0-py3-none-any.whl` includes `app/frontend/index.html` and
`app/frontend/static/*`. In a clean venv:

- `docket --version` → `Docket 2.0.0`
- `docket-mcp --version` → `Docket MCP 2.0.0`
- `docket-mcp --lang es --list-tools` → Spanish descriptions
- dashboard at `/` → 200

## Known issues

- In this environment, `example.com` fails TLS verification
  (`CERTIFICATE_VERIFY_FAILED`), while `python.org` verifies fine. It is an
  environment trust-store issue, not a Docket bug; the MCP returns a clear error
  and suggests trying the bare domain.
- `crt.sh` can be slow or unresponsive; `subdomain_scan` returns `partial` with
  hosts from CertSpotter/HackerTarget and a warning.
- GitHub without a token has a 60 requests/hour limit; `github_lookup` may
  return `partial`.
- The `.exe` is unsigned; SmartScreen may warn.
- Country source cards are shown in their original language.
- The history date picker uses the browser's native control, so its format
  depends on the operating system.

## Reproduce

```bash
python -m unittest discover -s tests/unit -t .
DOCKET_INTEGRATION=1 python -m unittest discover -s tests/unit -t .
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
python -m app --check
```
