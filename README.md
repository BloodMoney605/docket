<div align="center">

<img src="https://raw.githubusercontent.com/BloodMoney605/docket/main/docs/assets/logo.svg" width="72" alt="Docket logo">

# Docket

**Local-first OSINT, illuminated.**

Investigate domains, IPs, emails, phones, usernames and GitHub from one local dashboard —
or let your AI agent do it through the built-in MCP server.

[![tests](https://img.shields.io/badge/tests-242%20passing-42e0b0)](https://github.com/BloodMoney605/docket/blob/main/docs/TEST_REPORT.en.md)
[![license](https://img.shields.io/badge/license-MIT-42e0b0.svg)](https://github.com/BloodMoney605/docket/blob/main/LICENSE)
[![python](https://img.shields.io/badge/python-3.10%2B-3775a9.svg)](https://github.com/BloodMoney605/docket/blob/main/pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-server-42e0b0.svg)](https://github.com/BloodMoney605/docket/blob/main/docs/MCP.md)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-42e0b0.svg)](https://github.com/BloodMoney605/docket/blob/main/CONTRIBUTING.en.md)

[English](README.md) · [Español](README.es.md)

</div>

![Docket demo](https://raw.githubusercontent.com/BloodMoney605/docket/main/docs/assets/demo-en.gif)

## Why Docket?

- **Local-first by default.** Loopback only, SQLite on your machine, no telemetry,
  no accounts, no mandatory API keys.
- **20 usable OSINT modules, plus one disabled reference.** DNS, RDAP/WHOIS,
  subdomains, typosquatting, TLS, HTTP posture, Wayback, IP intelligence, email
  security, phone intelligence, file intelligence, PCAP intelligence, crypto
  validation, username enumeration, web/social mentions, GitHub, Google dorks
  and a local toolbox. Dark Web Search remains visible but is explicitly marked
  as not usable.
- **Correlated intelligence.** Every investigation builds an entity graph, a
  timeline and an executive report with corroborated evidence and pivots.
- **An MCP server for AI agents.** Claude, Cursor, VS Code, Windsurf and any MCP
  client can call Docket's modules as tools. 23 tools (22 usable, plus
  `darkweb_search` which reports that Dark Web is unavailable), one local
  process, English or Spanish instructions (`DOCKET_MCP_LANG`).
- **Bilingual dashboard.** Spanish first, with a one-click English toggle in the
  sidebar. Dates, numbers, status labels and errors follow the selected language.
- **One command to run.** `pipx install docket-osint`, `docker compose up`, a
  Windows binary or `python -m app`.
- **A dashboard with identity.** 15 real Argentina and Malvinas photographs
  rotating in the background, language flags in the language switch, and a
  small Argentina / Malvinas Argentinas marker in the sidebar.
- **More useful profiles.** Explicit country when the source publishes it, and
  photo/name links to the original profile.
- **Safe by construction.** SSRF-safe HTTP client, private-network blocking, DNS
  rebinding protection, strict target validation, size/time limits and secrets
  kept out of logs.
- **Built for humans.** Live results over SSE, searchable history, comparison
  with the previous run and JSON, Markdown, CSV or PDF exports.

## Quickstart

### 1. pipx (recommended)

```bash
pipx install docket-osint
Docket
```

Open <http://127.0.0.1:8765/>. The dashboard is served locally; nothing is
uploaded.

> Until the first PyPI release is live, install straight from GitHub:
> `pipx install "git+https://github.com/BloodMoney605/docket.git"`
> Or from a clone: `git clone https://github.com/BloodMoney605/docket.git && cd docket && python -m pip install -e .`

### 2. Docker

```bash
docker compose up --build
# http://127.0.0.1:8765
```

Or without Compose:

```bash
docker run --rm -p 127.0.0.1:8765:8765 -v docket-data:/data docket-osint
```

The port is published only on `127.0.0.1` on purpose: the dashboard has no login
and is not meant to be exposed to the Internet. See [Security](#security).

### 3. Prebuilt binaries

Download the portable ZIP from
[Releases](https://github.com/BloodMoney605/docket/releases). Inside the ZIP,
`Docket.exe` sits at the root: unzip it and run it. Python is not required.
Linux and macOS builds (`Docket-linux`, `Docket-macos`) are published as
standalone release assets, and a `Docket-<version>-all.zip` bundles all three
binaries at the root. On Linux and macOS, run `chmod +x Docket-linux` (or
`Docket-macos`) first. The binaries are not code-signed, so SmartScreen may warn
on first launch; see [docs/CODE_SIGNING.md](docs/CODE_SIGNING.en.md).

### 4. From source

```bash
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m app
```

Python 3.10+ is the only requirement. No Node, npm, Docker or external database.

## Use it with AI agents (MCP)

Docket ships a [Model Context Protocol](https://modelcontextprotocol.io/) server.
It exposes the same modules as tools and runs over stdio, so the data never
leaves your machine.

```bash
pipx install "docket-osint[mcp]"
```

Claude Desktop — add this to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

Cursor — add this to `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

The server is English by default. Set `DOCKET_MCP_LANG=es` or pass `--lang es`
for Spanish instructions, tool descriptions and error hints.

Then ask your agent:

> Use Docket to investigate example.com. Start with `detect_target`, then run DNS,
> RDAP, TLS and HTTP. Summarize the findings, cite the sources and list anything
> that needs verification.

Available tools:

| Tool | What it does |
|---|---|
| `detect_target` | Classify a string as domain, IP, URL, email, username, GitHub repo or text |
| `dns_lookup` | A, AAAA, MX, NS, TXT, SOA, CNAME and CAA over DNS-over-HTTPS |
| `whois_lookup` | RDAP/WHOIS registration data for a domain or IP |
| `subdomain_scan` | Certificate Transparency, CertSpotter, HackerTarget and a DNS dictionary |
| `typosquatting_scan` | Permutations, DNS resolution and clone/login detection (`check_http=True`) |
| `tls_certificate` | Issuer, subject, validity, SANs, cipher, TLS version and fingerprint |
| `http_headers` | Status, redirects, headers, cookies, technologies, robots and score |
| `wayback_history` | First/last capture, count and archived links |
| `ip_intelligence` | Geolocation, ASN/ISP, PTR, RDAP and passive ports/CVEs |
| `host_intelligence` | Combined DNS, ASN, RDAP, passive ports, CDN and HTTP posture |
| `email_security` | MX, SPF, DMARC, DKIM, Gravatar, disposable domains and typos |
| `phone_intelligence` | Phone validation, region, carrier, timezone and line type |
| `file_intelligence` | Local file hashes, metadata, strings, IOCs, PDF/Office/PE and PCAP detection |
| `pcap_intelligence` | Local PCAP summary, talkers, DNS, HTTP and TLS SNI |
| `crypto_intelligence` | Local Bitcoin/Ethereum address validation |
| `username_search` | Dozens of platforms with per-site method and confidence |
| `web_mentions` | Public APIs and LinkedIn/X/Instagram/Reddit/social search links |
| `github_lookup` | User or owner/repo: profile, repos, orgs, activity, forks and emails |
| `toolbox` | Defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs and URL normalization |
| `google_dorks` | Ready-to-use Google, Bing and DuckDuckGo queries |
| `investigate` | Parallel sweep over a target with `fast` and `full` modes |
| `list_modules` | Discover every module and its accepted target types |

Full configuration for Windows, Cursor, VS Code and Windsurf:
[docs/MCP.md](docs/MCP.md).

## Modules

| Module | Input | What it does |
|---|---|---|
| **DNS** | domain | A, AAAA, MX, NS, TXT, SOA, CNAME and CAA via DoH, with TTLs |
| **WHOIS / RDAP** | domain, IP | Registrar, dates, statuses, nameservers, contacts, abuse, DNSSEC |
| **Subdomains** | domain | crt.sh + CertSpotter + HackerTarget + dictionary and DNS |
| **Typosquatting** | domain | Permutations, DNS and defensive clone/login detection |
| **TLS** | domain, URL | Issuer, subject, validity, days left, SANs, cipher, TLS and SHA-256 |
| **HTTP** | domain, URL | Status, redirects, headers, cookies, tech, robots, sitemap and score |
| **Wayback** | domain, URL | First/last capture, count and archived links |
| **IP Intelligence** | domain, IP | Geo, ASN/ISP, PTR, RDAP and passive ports/CVEs from Shodan InternetDB |
| **Host Intelligence** | domain, IP | DNS, PTR, ASN, RDAP, passive ports/CVEs, CDN and HTTP posture |
| **Email Security** | email | MX, SPF, DMARC, DKIM, Gravatar, disposable domains and typos |
| **Phone Intelligence** | phone | Validation, country, region, carrier, timezone and line type with libphonenumber |
| **File Intelligence** | file | Hashes, entropy, strings, IOCs, EXIF, PDF, Office/ZIP and PE metadata |
| **PCAP Intelligence** | pcap | Packets, talkers, DNS, HTTP and TLS SNI from local captures |
| **Crypto Intelligence** | crypto | Local Bitcoin/Ethereum address validation; no blockchain lookup |
| **Username** | username | 48 platforms with method and confidence; Instagram, Minecraft and Roblox APIs |
| **Web & Social Mentions** | username | Public API mentions plus LinkedIn, X, Instagram, Reddit and web searches |
| **GitHub / Forks** | username, `owner/repo` | Profile, repos, orgs, activity, contributors, emails and forks |
| **Toolbox** | text | Defang/refang, Base64, JWT, hashes, MAC/OUI, IOCs, URL and extraction |
| **Google Dorks** | domain or person | Prepared queries with links to Google, Bing and DuckDuckGo |
| **Countries** | — | Directory of OSINT sources by country (in progress) |

The dashboard auto-detects the target type and selects a `fast` or `full` plan.
The MCP server exposes each module individually and an `investigate` orchestrator.

## Screenshots

The dashboard is Spanish-first. The sidebar toggle switches to English with one
click; the page reloads to apply the saved language.

| Home | Correlated intelligence |
|---|---|
| ![Docket home](docs/assets/docket-home-en.png) | ![Docket graph](docs/assets/docket-graph-en.png) |
| ![Phone intelligence](docs/assets/docket-phone-en.png) | [MCP documentation](docs/MCP.md) |

## Logo concepts

Docket uses a **node + dossier** mark: a connected graph inside a case-file
container. The three original concepts are in `docs/assets/`:

| Node | Dossier | Radar |
|---|---|---|
| ![Node logo](docs/assets/logo-docket-node.svg) | ![Dossier logo](docs/assets/logo-docket-dossier.svg) | ![Radar logo](docs/assets/logo-docket-radar.svg) |

The node mark is the current app icon; the dossier and radar marks are provided
as alternates for release banners, social previews and merch.

## How it compares

| | **Docket** | SpiderFoot | Maltego | theHarvester |
|---|---|---|---|---|
| Local dashboard | ✅ | ✅ | desktop | ❌ |
| No mandatory API keys | ✅ | ✅ | ⚠️ | ✅ |
| MCP server for AI agents | ✅ | ❌ | ❌ | ❌ |
| One-command install | ✅ | Docker | installer | pip |
| Minimal runtime dependencies | ✅ 2 packages | ❌ | ❌ | ❌ |
| Free and open source | MIT | MIT | proprietary | GPL |

Docket is not a replacement for a full attack-surface platform. It is a small,
auditable, local-first workspace for the first pass of an investigation.

## Security

- **Loopback by default.** The HTTP server binds to `127.0.0.1`. Remote binding
  requires `DOCKET_ALLOW_REMOTE=1` and a 24+ character `DOCKET_API_TOKEN`.
- **Container mode.** `DOCKET_CONTAINER=1` lets the app listen on `0.0.0.0`
  *inside* an isolated container. Publish the port only on `127.0.0.1` of the
  host, as the included `docker-compose.yml` does.
- **SSRF-safe HTTP client.** Private networks, loopback, link-local, cloud
  metadata endpoints and redirects to them are blocked; DNS is pinned to the
  resolved IP.
- **Strict validation.** Domains, IPs, URLs, emails, usernames and repos are
  normalized and validated before any request.
- **No secrets in logs or history.** `GITHUB_TOKEN` and `DOCKET_API_TOKEN` are
  redacted.
- **Authorized use only.** Docket reads public information. Respect each service's
  terms, local law and the target's privacy. Do not use it to harass, dox or
  surveil people.

See [SECURITY.md](SECURITY.en.md) for the full policy.

## Architecture

```text
app/
├── core/          configuration, paths, logging, errors, results, DoH
├── security/      validators, targets, SSRF-safe HTTP, TLS probe
├── engine/        registry, planner, engine, events
├── modules/       21 registered OSINT modules (20 usable)
├── api/           HTTP, SSE, local authentication
├── database/      SQLite schema and repository
├── exporters/     JSON, Markdown and CSV
├── mcp_server.py  MCP server for AI agents
└── frontend/      dashboard (HTML/CSS/JS, no build step)
tests/unit/        offline tests
tests/integration/ opt-in live tests
docs/              MCP, API, architecture, modules, security
scripts/check.py   compile, tests and secret scan
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.en.md),
[docs/MODULES.md](docs/MODULES.en.md), [docs/API.md](docs/API.en.md).

## Development

```bash
python -m unittest discover -s tests/unit -t .
python scripts/check.py
python -m app --check
```

MCP tests (requires the optional extra):

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

The 242 offline tests cover the engine, cancellation, timeouts, SSRF, database,
API/SSE, exporters, module parsers and the MCP server.

Live integration tests are opt-in:

```bash
DOCKET_INTEGRATION=1 python -m unittest discover -s tests/integration -t . -v
```

## Roadmap

- **v2.1** — interactive investigation graph with click-to-pivot.
- **v2.2** — case management, timeline and a one-click PDF dossier.
- **v2.3** — English UI / i18n.
- **v3.0** — local LLM copilot (Ollama) and a plugin SDK.

Have an idea? Open an issue or start a discussion.

## A note on the name

Docket is the project's definitive name. The engine
engine and modules are the same, but the old name was impossible to search and
did not match the scope. v2.0.0 is the relaunch.

## License

MIT. See [LICENSE](LICENSE).

If Docket saves you time, a ⭐ helps other people find it.
