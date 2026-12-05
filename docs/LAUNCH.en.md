[English](LAUNCH.en.md) · [Español](LAUNCH.md)

# Launch kit

Practical checklist and copy for the Docket v2.0.0 launch. Read the rules of every
community before posting: self-promotion is welcome in some places and banned in
others. Always disclose that you are the author.

## Positioning

**One line:** Local-first OSINT workspace with a web dashboard and an MCP server
for AI agents. 21 modules (20 usable), zero mandatory API keys, one command to run.

**Three proof points:**

1. **Local-first:** loopback only, SQLite on your machine, SSRF-safe client, no
   telemetry, no accounts.
2. **AI-native:** 23 MCP tools that Claude, Cursor, VS Code or Windsurf can call
   directly, in English or Spanish.
3. **Frictionless:** `pipx install docket-osint`, `docker compose up`, a Windows
   binary or `python -m app`.

**What it is not:** a cloud SaaS, a full attack-surface platform, a port scanner
or a doxxing tool. Say this before someone else does.

## Pre-launch checklist

- [ ] Rename the GitHub repository to `docket`.
- [ ] Set the description: "Local-first OSINT workspace with a web dashboard and
      an MCP server for AI agents."
- [ ] Add topics: `osint`, `cybersecurity`, `mcp`, `ai-agents`, `python`,
      `self-hosted`, `security-tools`, `reconnaissance`, `threat-intelligence`,
      `claude`, `cursor`.
- [ ] Upload `docs/assets/social-preview.png` as the social preview.
- [ ] Publish the v2.0.0 GitHub release with the wheel, sdist and `Docket.exe`.
- [ ] Publish `docket-osint` to PyPI.
- [ ] Build and push the Docker image to GHCR.
- [ ] Verify every badge and link in `README.md` and `README.es.md`.
- [ ] Enable GitHub Discussions.
- [ ] Create 5 "good first issue" issues.
- [ ] Record a 30–60 second video for X/LinkedIn (the GIF is for the README).
- [ ] Test the MCP setup on a clean machine or a fresh venv.
- [ ] Prepare a short answer for the questions in the playbook below.

## Show HN

**Title:** `Show HN: Docket – Local-first OSINT dashboard with an MCP server for AI agents`

**Body:**

```
Hi HN,

I built Docket, a local-first OSINT workspace. You give it a domain, IP, email,
username or GitHub repo, and it runs the relevant public-source modules in
parallel: DNS, RDAP, subdomains, TLS, HTTP headers, Wayback, IP intelligence,
email security, username checks, GitHub and more.

Two things make it different:

1. It is local-first. The server listens on loopback, the history lives in SQLite
   on your machine, there are no accounts and no mandatory API keys. The HTTP
   client blocks private networks and cloud metadata endpoints, pins DNS and
   caps size and time.

2. It ships an MCP server, so Claude, Cursor or any MCP client can call the same
   modules as tools. 23 tools, one local process, English or Spanish
   instructions, no cloud.

It also has a Windows binary, a Docker image, a zero-dependency Python core, and
exports to JSON, Markdown, CSV and PDF. The dashboard is Spanish-first with a
one-click English toggle.

GitHub: https://github.com/<owner>/docket
Demo GIF: https://github.com/<owner>/docket#readme

I would love feedback on the MCP tool design, the module selection and what you
would want next. Happy to answer anything.
```

Post between 8:00 and 10:00 AM ET, Tuesday to Thursday. Do not ask for upvotes.
Reply to every comment for the first six hours.

## Reddit

### r/osint

**Title:** `Docket – local-first OSINT dashboard with 21 modules (20 usable) and an MCP server (open source)`

**Body:**

```
Hi r/osint,

I have been building Docket, a local-first OSINT workspace. It runs a set of
public-source modules for a domain, IP, email, username or GitHub repo and shows
the results in a local dashboard with history and exports.

Modules: DNS, RDAP/WHOIS, subdomains, typosquatting, TLS, HTTP posture, Wayback,
IP intelligence, host intelligence, email security, username checks, GitHub,
Google dorks and a local toolbox.

It is local-first: loopback only, SQLite on your machine, no accounts, no
mandatory API keys, SSRF-safe HTTP client. The dashboard is Spanish-first with
an English toggle, and the MCP is available in both languages.

Repo: https://github.com/<owner>/docket

It is open source (MIT). I would appreciate feedback from people who do this
every day: which modules are missing, which results are noisy, and what would
make it fit your workflow. I am the author; happy to answer questions.
```

### r/selfhosted

**Title:** `Docket – self-hosted OSINT dashboard in one Docker command (no API keys)`

**Body:**

```
Docket is a local-first OSINT dashboard you can self-host. It runs 15 public-source
modules (DNS, RDAP, subdomains, TLS, HTTP, Wayback, IP intelligence, email
security, username checks, GitHub, dorks) and keeps history in SQLite.

Quick start:

  git clone https://github.com/<owner>/docket.git
  cd docket
  docker compose up --build

Then open http://127.0.0.1:8765.

The Compose file publishes the port only on 127.0.0.1 because the dashboard has
no login. Data lives in a named volume. No external database, no Redis, no API
keys.

It also ships an MCP server for AI agents (English/Spanish) and a Windows binary.
MIT licensed. Feedback welcome.
```

### r/ClaudeAI and r/mcp

**Title:** `I built a local MCP server that gives Claude 18 OSINT tools (DNS, RDAP, TLS, GitHub, email security)`

**Body:**

```
Docket is an open-source OSINT toolkit. I added an MCP server so Claude/Cursor can
call the modules directly, in English or Spanish.

Install:

  pipx install "docket-osint[mcp]"

Claude Desktop:

  {
    "mcpServers": {
      "Docket": {
        "command": "docket-mcp",
        "env": { "DOCKET_MCP_LANG": "en" }
      }
    }
  }

Example prompt: "Use Docket to investigate example.com. Start with detect_target,
then run DNS, RDAP, TLS and HTTP. Summarize the findings, cite the sources and
list anything that needs verification."

Tools: detect_target, dns_lookup, whois_lookup, subdomain_scan,
typosquatting_scan, tls_certificate, http_headers, wayback_history,
ip_intelligence, host_intelligence, email_security, username_search,
github_lookup, toolbox, google_dorks, investigate, list_modules.

Everything runs locally over stdio; no API keys are required.

Repo: https://github.com/<owner>/docket
MCP docs: https://github.com/<owner>/docket/blob/main/docs/MCP.md

I would love feedback on the tool schemas and the investigate orchestrator.
```

### r/cybersecurity

Check the self-promotion rules first. Prefer a discussion post about local-first
OSINT and MCP, not a bare link. If the moderators allow tool posts, use the
r/osint copy with a clear "I am the author" disclosure.

## X / Twitter thread

1. Most OSINT tools are either cloud SaaS with API keys or a pile of scripts.
   I wanted one local dashboard + one MCP server. Meet Docket. 🧵
2. Give it a domain, IP, email, username or repo. It runs 15 public-source
   modules in parallel and shows results live: DNS, RDAP, subdomains, TLS, HTTP,
   Wayback, IP intel, email security, GitHub, dorks.
3. Local-first: loopback only, SQLite on your machine, no accounts, no mandatory
   API keys. The HTTP client blocks private networks and metadata endpoints.
4. The part I use most: the MCP server. 23 tools for Claude/Cursor, one local
   process, English or Spanish, citations included.
   `pipx install "docket-osint[mcp]"`.
5. Also: Windows binary, Docker image, JSON/Markdown/CSV/PDF exports, 242
   offline tests, MIT.
6. Repo and demo: https://github.com/<owner>/docket
   If you try it, tell me which module is missing.

Attach the GIF to tweet 2. Do not ask for likes or retweets.

## LinkedIn

```
Most OSINT tooling forces a choice: a cloud platform with API keys and data
leaving your network, or a folder of scripts with no history and no interface.

I built Docket to take a third path: a local-first workspace with 15 public-source
modules, a dashboard, SQLite history, exports and an MCP server for AI agents.

- Loopback only, no accounts, no mandatory API keys.
- SSRF-safe HTTP client, private-network blocking, strict validation.
- 23 MCP tools for Claude, Cursor, VS Code or Windsurf, in English or Spanish.
- Windows binary, Docker image, zero-dependency Python core.
- MIT licensed.

Repo: https://github.com/<owner>/docket

I am the author and would value feedback from security and OSINT teams: what
would you need to adopt it in a real workflow?
```

## Product Hunt

- **Name:** Docket
- **Tagline:** Local-first OSINT, illuminated.
- **Description:** A local-first OSINT workspace with 15 public-source modules, a
  live dashboard, SQLite history, exports and an MCP server for AI agents. No
  accounts, no mandatory API keys, no telemetry.
- **Topics:** Security, Developer Tools, Artificial Intelligence, Open Source,
  Privacy.
- **First comment:** explain why local-first matters and ask which module the
  community wants next.

## Directories and lists

Submit after the README and the release are live:

- [ ] [awesome-mcp-servers](https://github.com/punkpeye/awesome-mcp-servers) —
      open a PR under "Security".
- [ ] [mcp.so](https://mcp.so/) — submit the server.
- [ ] [Smithery](https://smithery.ai/) — publish the server.
- [ ] [awesome-osint](https://github.com/jivoi/awesome-osint) — add Docket under
      "Tooling".
- [ ] [awesome-selfhosted](https://github.com/awesome-selfhosted/awesome-selfhosted)
      — add the Docker install.
- [ ] [awesome-python](https://github.com/vinta/awesome-python) — only if it fits
      the security section.
- [ ] Hacker News, Reddit and X on the same day; directories the day after.

## Response playbook

**"Why not just use SpiderFoot/Maltego?"**
Docket is smaller and local-first, has zero runtime dependencies and an MCP server.
It is not a replacement for a full platform; it is the first pass of an
investigation.

**"Isn't this a doxxing tool?"**
It only reads public sources, blocks private networks and metadata endpoints, and
documents authorized use. It does not scan ports or bypass authentication.

**"Windows Defender flags the exe."**
The binary is not code-signed. Build from source, use `pipx` or Docker, or add an
exclusion after verifying the checksum. Code signing is on the roadmap.

**"The UI is in Spanish."**
Yes, Spanish-first, with a one-click English toggle in the sidebar. The MCP
speaks both languages. Contributions are welcome.

**"Does it scan ports?"**
No. IP intelligence uses Shodan InternetDB, which is passive. There is no active
scanning.

**"Why MCP?"**
It turns the same audited modules into tools an agent can compose, with sources
and warnings, without sending data to a third-party API.

## After the launch

- Reply to issues within 24 hours for the first week.
- Label good first issues and link them in the README.
- Publish a short "what I learned" post with real numbers after two weeks.
- Ship one visible improvement per week for the first month.
- Do not chase stars with follow-for-follow or star exchanges. It does not work
  and it damages credibility.
