[English](MCP.md) · [Español](MCP.es.md)

# Docket MCP server

Docket ships a [Model Context Protocol](https://modelcontextprotocol.io/) server
that exposes every OSINT module as a tool. It runs locally over stdio, so the
AI client and the data stay on your machine.

- **Server name:** `Docket OSINT`
- **Command:** `docket-mcp`
- **Transport:** stdio by default; `sse` and `streamable-http` are also available
- **Tools:** 23
- **API keys:** none required
- **Languages:** English and Spanish (`DOCKET_MCP_LANG` or `--lang`)

## Language

The server is English by default. To get Spanish instructions, tool
descriptions and error hints:

```bash
DOCKET_MCP_LANG=es docket-mcp
# or
docket-mcp --lang es
```

In Claude Desktop:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp",
      "env": { "DOCKET_MCP_LANG": "es" }
    }
  }
}
```

On Windows PowerShell:

```powershell
$env:DOCKET_MCP_LANG="es"; docket-mcp
```

The structured data returned by the modules is language-neutral. Warnings and
descriptions coming from public sources may appear in their original language.

## Install

```bash
pipx install "docket-osint[mcp]"
```

If you are working from the repository:

```bash
git clone https://github.com/BloodMoney605/docket.git
cd docket
python -m pip install -e ".[mcp]"
```

Verify the installation:

```bash
docket-mcp --version
docket-mcp --list-tools        # 23 MCP tools in the selected language
docket-mcp --list-modules      # 17 OSINT modules
```

The MCP server needs the `mcp` Python package. The core dashboard does not.

## Claude Desktop

Edit `claude_desktop_config.json`:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux:** `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

If `docket-mcp` is not on the PATH used by Claude Desktop, use the absolute path:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "C:\\Users\\<you>\\.local\\bin\\docket-mcp.exe"
    }
  }
}
```

With pipx on Windows the script usually lives in
`%USERPROFILE%\.local\bin\docket-mcp.exe`. Run `pipx ensurepath` and restart the
client after changing the PATH.

If you prefer to run from the repository without installing the console script:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "C:\\path\\to\\docket-osint"
    }
  }
}
```

Restart Claude Desktop and look for the hammer/tools icon. The server should
appear as **Docket OSINT**.

## Cursor

Create `.cursor/mcp.json` in your project (or use the global Cursor settings):

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

Open **Settings → MCP** and confirm that Docket is connected.

## VS Code

Add the server to `.vscode/mcp.json`:

```json
{
  "servers": {
    "Docket": {
      "type": "stdio",
      "command": "docket-mcp"
    }
  }
}
```

## Windsurf

Add the server to `~/.codeium/windsurf/mcp_config.json`:

```json
{
  "mcpServers": {
    "Docket": {
      "command": "docket-mcp"
    }
  }
}
```

## Example prompts

```
Use Docket to investigate example.com. Start with detect_target, then run DNS,
RDAP, TLS and HTTP. Summarize the findings, cite the sources and list anything
that needs verification.
```

```
Check whether the email security of example.com is healthy: MX, SPF, DMARC and
DKIM. Explain each warning in plain language.
```

```
I have a username. Use username_search and github_lookup, then list only the
profiles with high confidence. Do not guess.
```

```
Investigate this IP with ip_intelligence and host_intelligence. Explain the
passive ports and any CVEs, and say what you could not verify.
```

```
Run investigate in full mode for example.org, then produce a short executive
summary with the most important risks and the evidence behind each one.
```

## Tools

| Tool | Input | Notes |
|---|---|---|
| `detect_target` | `value` | No network. Returns the normalized value and target type. |
| `dns_lookup` | `domain` | A, AAAA, MX, NS, TXT, SOA, CNAME, CAA. |
| `whois_lookup` | `target` | RDAP for a domain or IP. |
| `subdomain_scan` | `domain` | Slow: queries several public sources. |
| `typosquatting_scan` | `domain` | Resolves permutations; `check_http=True` adds clone detection (slower). |
| `tls_certificate` | `host`, `port` | Default port 443. |
| `http_headers` | `url_or_domain` | Includes robots.txt, sitemap.xml and a 0–100 score. |
| `wayback_history` | `url_or_domain` | Internet Archive availability and CDX. |
| `ip_intelligence` | `target` | Passive data from Shodan InternetDB; no scanning. |
| `host_intelligence` | `target` | Consolidated host overview; heavier. |
| `email_security` | `email` | MX, SPF, DMARC, DKIM, Gravatar and typos. |
| `phone_intelligence` | `phone` | Country, region, carrier, timezone and line type. |
| `file_intelligence` | `path` | Local file hashes, metadata, strings, IOCs, PDF/Office/PE. |
| `pcap_intelligence` | `path` | Local PCAP packets, talkers, DNS, HTTP and TLS SNI. |
| `crypto_intelligence` | `address` | Local Bitcoin/Ethereum validation; experimental/unstable; no blockchain lookup. |
| `darkweb_search` | `query` | Intentionally unavailable: no Tor, no `.onion` indexes, no network access. |
| `username_search` | `username` | Dozens of platforms; slow by design. |
| `web_mentions` | `username` | Public APIs plus LinkedIn/X/Instagram/Reddit/social search links. |
| `github_lookup` | `target` | Username or `owner/repo`. |
| `toolbox` | `action`, `input`, `mode` | Offline utilities. |
| `google_dorks` | `target` | Generates search URLs; does not scrape. |
| `investigate` | `target`, `mode` | Parallel sweep: `fast` or `full`. |
| `list_modules` | — | Capabilities and accepted target types. |

`darkweb_search` is the only disabled tool: it always returns `module_unavailable`
and never contacts Tor or `.onion` indexes.

Every tool returns a JSON object with `ok`, `module`, `target`, `target_type`,
`status`, `duration_ms`, `data`, `sources`, `warnings` and `errors`. On failure
it returns `ok: false` and an `error` object with a stable code:
`invalid_target`, `incompatible_target`, `unknown_module`, `module_unavailable`,
`timeout`, `module_error` or `config_error`.

## Configuration

The MCP server reads the same environment as the dashboard. The most useful
variables:

| Variable | Default | Why |
|---|---|---|
| `GITHUB_TOKEN` | empty | Raises the GitHub API limit from 60 to 5,000 requests/hour |
| `DOCKET_HTTP_TIMEOUT` | `15` | Per-request timeout in seconds |
| `DOCKET_MODULE_TIMEOUT` | `45` | Default module budget |
| `DOCKET_MAX_RESPONSE_BYTES` | `1500000` | Response cap for the safe HTTP client |
| `DOCKET_LOG_LEVEL` | `INFO` | Logging level |

`GITHUB_TOKEN` is optional and is never included in tool results.

## HTTP transport

For a local network or a custom client you can run the server over HTTP:

```bash
docket-mcp --transport streamable-http --host 127.0.0.1 --port 8766
```

The default is stdio because it is the simplest and safest option. Do not expose
the HTTP transport to the Internet without a reverse proxy, authentication and
TLS: the tools make outbound requests on your behalf.

## Security

- Every tool reuses the dashboard's SSRF-safe HTTP client: private networks,
  loopback, link-local, cloud metadata endpoints and redirects to them are
  blocked; DNS is pinned to the resolved IP.
- Targets are validated before any request.
- Secrets are redacted from results and logs.
- The server sends no telemetry.
- Use it only for authorized, legitimate research. Results are evidence to
  verify, not conclusions.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `docket-mcp: command not found` | Run `pipx ensurepath`, restart the client, or use the absolute path |
| `ModuleNotFoundError: mcp` | Install the extra: `pipx install "docket-osint[mcp]"` |
| Claude Desktop does not show Docket | Validate the JSON, restart the app, check the MCP logs |
| A tool returns `timeout` | Increase `DOCKET_MODULE_TIMEOUT` or use a narrower tool |
| GitHub returns `rate_limited` | Set `GITHUB_TOKEN` |
| Empty or partial results | The public source may be down; check `warnings` and `errors` |

## Development

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

The test suite covers target validation, module adapters, timeouts, incompatible
targets, the `investigate` orchestrator and the stdio protocol handshake.

