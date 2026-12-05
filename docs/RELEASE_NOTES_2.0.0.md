[English](RELEASE_NOTES_2.0.0.md) · [Español](RELEASE_NOTES_2.0.0.es.md)

# Docket 2.0.0 — Local-first OSINT, illuminated

Docket is the project's definitive name: 21 modules (20 usable), a local dashboard, a
self-contained Python package, a Docker image and an MCP server for AI agents.

## Highlights

- **MCP server with 23 tools.** Claude Desktop, Cursor, VS Code, Windsurf and
  any MCP client can call DNS, RDAP, subdomains, TLS, HTTP, Wayback, IP
  intelligence, email security, username checks, GitHub, the toolbox and the
  `investigate` orchestrator. `darkweb_search` is present only to report that
  Dark Web is unavailable. Local stdio, no API keys.
- **New identity.** Docket means *lighthouse* in Spanish. New logo, dashboard,
  README in English and Spanish, demo GIF and social preview.
- **Self-contained package.** `pipx install docket-osint` installs the dashboard,
  the `Docket` command and the `docket-mcp` command. The frontend now lives inside
  the Python package, so the wheel works outside the repository.
- **Docker.** `docker compose up --build` starts the dashboard with a persistent
  volume. The port is published on `127.0.0.1` only.
- **Container mode.** `DOCKET_CONTAINER=1` allows `0.0.0.0` inside an isolated
  container without weakening the loopback default on the host.
- **242 offline tests**, including the MCP protocol handshake, target
  validation, timeouts and the orchestrator.
- **CI for the MCP extra.** A dedicated job installs `.[mcp]` and runs the MCP
  suite on every push.
- **Explicit module status.** Dark Web Search stays visible but is not usable: it
  never uses Tor, `.onion` indexes or the network. Crypto Intelligence is marked
  as unstable/experimental.

## Install

```bash
# Dashboard
pipx install docket-osint
Docket

# Dashboard + MCP server
pipx install "docket-osint[mcp]"
docket-mcp --version
```

Docker:

```bash
docker compose up --build
# http://127.0.0.1:8765
```

Windows: download `Docket.exe` from the release assets.

## Breaking changes

- The project and package are now **Docket** / **docket-osint**.
- The command is `Docket` (previously `docket`); the MCP command is `docket-mcp`.
- Environment variables use the `DOCKET_*` prefix.
- The data directory and database are `docket` / `docket.db`.
- There is no automatic migration from the one-day-old `docket` data directory.
  Set `DOCKET_DATA_DIR` and `DOCKET_DB_PATH` if you want to reuse an old database.

## Assets and checksums

| File | SHA-256 |
|---|---|
| `docket_osint-2.0.0-py3-none-any.whl` | `0FB9EB3BF3421F59DEE21726B5078B7D9A797DF0CB32F81413694810B71CBEB5` |
| `docket_osint-2.0.0.tar.gz` | `9C8857D45ECB99E3136218C2FB684AC663437BB32F5F7F1E21B7AA00F8FB1013` |
| `Docket.exe` | `9F0FFED4DC1F2243F43575C7460CA8F74A45AB7B1AA106D9AD143C62FF9D06E7` |
| `Docket-2.0.0-win64.zip` | `CC236ADCA1CB5D6DBDDFD9FD2D281B1B71EDB9090E8F7E3ECD5B56F0260930A8` |

## Known issues

- The dashboard is Spanish-first and includes a one-click English UI toggle.
  MCP tool descriptions and outputs follow `DOCKET_MCP_LANG`.
- The Windows binary is not code-signed. SmartScreen may warn on first launch;
  build from source or use `pipx`/Docker if you prefer.
- IP intelligence is passive (Shodan InternetDB); there is no active port
  scanning.
- Public sources such as crt.sh and the Wayback Machine can be slow or rate
  limited. Results are partial and include warnings when that happens.

## Security

Docket binds to loopback by default, blocks private networks and cloud metadata
endpoints, pins DNS, validates every target and keeps secrets out of logs and
history. Use it only for authorized, legitimate research. See
[SECURITY.md](../SECURITY.md).

## Thanks

Thanks to everyone who tested the early Docket builds and reported parser and
timeout bugs. This release is for you.
