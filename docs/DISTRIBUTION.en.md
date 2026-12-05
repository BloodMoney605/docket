# Docket distribution

Checklist to make Docket frictionless to install and visible in OSINT channels.

## Identity

- Name: **Docket**
- Package: `docket-osint`
- Commands: `docket`, `docket-mcp`
- Environment: `DOCKET_*`
- Repository: `https://github.com/<owner>/docket`
- Docker image: `ghcr.io/<owner>/docket` or Docker Hub `<owner>/docket`

> The GitHub remote must be renamed to `docket` as part of
> the launch. GitHub keeps redirects for old links.

## PyPI

```bash
python -m build
python -m twine upload dist/*
pipx install docket-osint
docket --version
docket-mcp --version
```

## Docker

```bash
docker build -t <owner>/docket:2.0.0 .
docker tag <owner>/docket:2.0.0 <owner>/docket:latest
docker push <owner>/docket:2.0.0
docker push <owner>/docket:latest
```

Publish the port only on `127.0.0.1`.

## GitHub

Suggested topics:

```text
osint
osint-tools
mcp
ai-agents
reconnaissance
security-tools
threat-intelligence
local-first
privacy
python
docker
```

Minimum release assets:

- `docket.exe`
- `Docket-2.0.0-win64.zip`
- `docket_osint-2.0.0-py3-none-any.whl`
- SHA-256 checksums
- changelog and demo GIF

## README and demo

- 60-second GIF: target → graph → timeline → report → MCP.
- Phone intelligence screenshot.
- Honest comparison with Sherlock, Maigret, SpiderFoot and PhoneInfoga.

## Launch

1. Publish wheel and container.
2. Create `v2.0.0` release.
3. Submit PRs to `awesome-osint`, `OSINT-Framework` and tool lists.
4. Post on Hacker News, r/OSINT, X and LinkedIn.
5. Short videos: “Docket in 60 seconds” and “Docket + Claude/Cursor”.
6. Answer issues and ship releases every 2–4 weeks.

## Metrics

- Weekly PyPI installs.
- Stars and forks.
- Answered issues.
- Time to first response.
- Modules and checks per release.
