[English](ARCHITECTURE.en.md) · [Español](ARCHITECTURE.md)

# Architecture

## Layers

```text
app/frontend/        Dashboard HTML/CSS/JS, no build step
app/api/             HTTP server, JSON, SSE and static files
app/exporters/       JSON, Markdown and CSV
app/modules/         21 registered OSINT modules (20 usable)
app/engine/          Registry, planning, execution, events
app/database/        SQLite schema and repository
app/security/        Validation, targets, SSRF-safe HTTP, TLS
app/core/            Configuration, paths, logging, errors, results, DoH
app/mcp_server.py    MCP server for AI agents
```

Dependencies point downward. A module knows the context and the result; it does
not know the API or the interface. The engine does not know each source's
details.

## Lifecycle of an investigation

1. The API receives a target and, optionally, an explicit type.
2. `security.targets` normalizes and classifies it (domain, IP, email, URL,
   username, repository or text).
3. `engine.planner` builds the module list from type and mode. If
   `include_dorks` is enabled and the type is compatible, it appends `dorks`.
4. `database.Repository` creates the investigation and the `queued` rows.
5. `InvestigationEngine` starts a coordinator thread and one thread per module,
   limited by a semaphore (`DOCKET_MAX_WORKERS`).
6. Each module receives `ModuleContext` with target, options, HTTP client,
   cancellation event and deadline.
7. The result is validated against the common schema, stored in SQLite and
   published to the event bus.
8. The API serves the bus over SSE; the frontend updates steps and cards.
9. When it finishes, the investigation is `completed`, `partial`, `failed` or
   `cancelled`.

## States

- Investigation: `queued`, `running`, `completed`, `partial`, `failed`, `cancelled`.
- Module: `queued`, `running`, `ok`, `partial`, `error`, `cancelled`.

`partial` means at least one module failed and another produced a result.
`failed` means all of them failed.

## Concurrency, timeout and cancellation

- Semaphore with `DOCKET_MAX_WORKERS`.
- Per-module timeout (`DOCKET_MODULE_TIMEOUT` or the `ModuleSpec`).
- Per-request timeout (`DOCKET_HTTP_TIMEOUT`).
- Retries with exponential backoff and jitter for GET/HEAD; `Retry-After` is
  respected up to 10 seconds.
- Per-host limiter (`DOCKET_RATE_LIMIT_PER_SECOND`).
- Cooperative cancellation: the coordinator finalizes pending modules and
  in-flight modules are discarded when they finish. Completed results are
  preserved. A blocked socket cannot be killed from Python; the timeout bounds
  the wait.

## Events and SSE

`engine/events.py` keeps one channel per investigation with:

- a backlog of up to 1000 sequenced events;
- `queue.Queue` subscribers;
- sentinel-based closing;
- a snapshot for diagnostics.

The API exposes `GET /api/investigations/{id}/events` with `text/event-stream`
and chunked transfer. Each event has `id`, `event` and JSON `data`. The frontend
deduplicates by module and, if SSE fails, polls every 1.5 s.

## Common result

```json
{
  "schema_version": 1,
  "module": "dns",
  "target": "example.com",
  "target_type": "domain",
  "status": "ok",
  "started_at": "2026-01-01T00:00:00+00:00",
  "finished_at": "2026-01-01T00:00:01+00:00",
  "duration_ms": 1000,
  "sources": [{"name": "Cloudflare DoH", "url": "...", "retrieved_at": "..."}],
  "data": {},
  "warnings": [],
  "errors": []
}
```

No consumer needs module-specific logic to store, list or export.

## Database

- `investigations`: target, type, mode, status, dates, duration and error.
- `module_results`: one row per module, with JSON for sources, data, warnings
  and errors.
- `PRAGMA journal_mode=WAL`, foreign keys and cascading deletes.
- Migrations through `PRAGMA user_version`.
- Parameterized queries and `LIKE` escaping.

## Network security

`security/net.py` is the only HTTP egress point:

- Normalizes the URL and requires `http`/`https`.
- Resolves the host; if the system resolver fails, uses DNS-over-HTTPS.
- Rejects private, loopback, link-local, multicast, reserved or cloud metadata
  IPs.
- Pins the resolved IP to the connection (anti DNS rebinding).
- Revalidates every redirect and removes sensitive headers when the host
  changes.
- Limits redirects, time and size; decompresses with a cap.
- Retries only idempotent operations.

`security/tlsprobe.py` uses the same public resolution and IP pinning to inspect
certificates.

## API and frontend

- The API validates `Host` on loopback (anti DNS rebinding) and `Origin` on
  POST/DELETE.
- It serves static files only from `app/frontend/`, without traversal.
- It applies CSP, `X-Content-Type-Options`, `X-Frame-Options` and
  `Referrer-Policy`.
- The frontend uses `esc()` for all external data, `safeUrl()` for links and
  loads no third-party resources.

## Paths and compatibility

`core/paths.py` calculates the data directory per operating system and supports
`DOCKET_DATA_DIR`. In source mode the root is the repository; in the PyInstaller
executable, `app_root()` points to the `.exe` folder (for `.env`) and
`resource_root()` to `_MEIPASS` (for the bundled frontend). The database is
created on first start.

## Name and branding

`app/core/branding.py` centralizes name, slug, version and User-Agent. The
project name is Docket; changing it there updates the program.
