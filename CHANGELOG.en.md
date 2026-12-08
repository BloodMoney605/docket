[English](CHANGELOG.en.md) · [Español](CHANGELOG.md)

# Changelog

## [2.0.1] - 2026-12-08

### Publishing and distribution

- Docket is published on PyPI as `docket-osint`.
- Linux and macOS binaries in the releases, plus the portable Windows ZIP.
- Stable macOS Intel CI; binaries are no longer tracked in the repo.
- Fixed PyPI metadata, repository URLs and installation docs.

## [2.0.0] - 2026-11-29

### Relaunch as Docket

- New name, logo, dashboard, English/Spanish README, demo GIF and social preview.
- Self-contained `docket-osint` package: the frontend lives inside `app/` and the
  wheel installs the dashboard, `docket` and `docket-mcp`.
- Dockerfile, `docker-compose.yml` and container mode (`DOCKET_CONTAINER=1`) with
  the port published only on `127.0.0.1`.
- Bilingual UI: Spanish by default, English with one click; dates, numbers,
  status labels and common errors follow the selected language.
- Bilingual MCP: `DOCKET_MCP_LANG=es` or `--lang es` for Spanish instructions, tool
  descriptions and error hints.
- Bilingual dashboard: Spanish by default, English with one click. Dates,
  numbers, status labels and common errors follow the selected language.
- Bilingual MCP: `DOCKET_MCP_LANG=es` or `--lang es` for Spanish instructions, tool
  descriptions and error hints.

### MCP

- MCP server with 23 tools: `detect_target`, `dns_lookup`, `whois_lookup`,
  `subdomain_scan`, `typosquatting_scan`, `tls_certificate`, `http_headers`,
  `wayback_history`, `ip_intelligence`, `host_intelligence`, `email_security`,
  `phone_intelligence`, `file_intelligence`, `pcap_intelligence`,
  `crypto_intelligence`, `username_search`, `web_mentions`, `github_lookup`,
  `toolbox`, `google_dorks`, `darkweb_search`, `investigate` and `list_modules`.
  `darkweb_search` only reports that Dark Web is unavailable.
- **Visible module state:** Dark Web is shown as not usable and Crypto as
  unstable in the dashboard, API and MCP.
- stdio transport by default; optional `sse` and `streamable-http`.
- Protocol, target validation, timeout, orchestrator and bilingual tests.

### Breaking changes

- Environment variables use the `DOCKET_*` prefix.
- Command `docket` (previously `docket`); MCP command `docket-mcp`.
- Data directory `docket` and database `docket.db`.

## [1.1.4] - 2026-11-28

- Initial public Docket release with DNS, RDAP, subdomains, TLS, HTTP, Wayback, IP
  intelligence, host intelligence, email, username, GitHub, countries, toolbox
  and Google dorks modules.
- Local dashboard with SSE, SQLite history, JSON/Markdown/CSV/PDF exports.
- Windows, Linux and macOS executables; no mandatory API keys.
